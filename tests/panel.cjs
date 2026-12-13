// Run with Playwright available in NODE_PATH. No real threads, credentials or model.
const {chromium} = require("playwright");
const {spawn} = require("node:child_process");
const {createInterface} = require("node:readline");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const home = fs.mkdtempSync(path.join(os.tmpdir(), "prompt-test-"));
const folder = path.resolve(__dirname,"../plugins/prompt-assistant");
const child = spawn("python3",["-B","-c",`
import server
server.host.generate = lambda rules, p: '请逐日列出最近 7 天的日志。' if 'draft' in p else '请验证输出是否按天排列。'
server.host.history = lambda m, p: {'data': [{'id':'11111111-1111-1111-1111-111111111111','name':'日志验收'}]} if m=='thread/list' else {'data':[{'items':[{'type':'userMessage','content':[{'type':'text','text':'看最近7天日志'}]}]}]}
server.main()
`], {cwd:folder, env:{...process.env,HOME:home}});
const pending = new Map();
createInterface({input:child.stdout}).on("line", line => {
  const msg=JSON.parse(line);
  pending.get(msg.id)(msg);
  pending.delete(msg.id);
});
let counter = 0;
function rpc(method, params) {
  return new Promise(resolve=>{
    const id=++counter;
    pending.set(id,resolve);
    child.stdin.write(JSON.stringify({jsonrpc:"2.0", id, method, params})+"\n");
  });
}
async function main(){
  const html=(await rpc("resources/read",{uri:"ui://prompt-assistant/panel.html"})).result.contents[0].text;
  assert(!html.includes("fetch("));
  assert.equal(html.match(/<!doctype html>/gi).length, 1);
  assert(!html.includes("__PROMPT_VERSION__"));
  const browser=await chromium.launch({headless:true,channel:"chrome"});
  try {
    const page=await browser.newPage({viewport:{width:340,height:820}});
    page.setDefaultTimeout(5000);
    const errors=[], calls=[];
    page.on("pageerror",e=>errors.push(e.message));
    let current = "11111111-1111-1111-1111-111111111111";
    await page.exposeFunction("respond",async req=>{
      if (req.method==="ui/initialize") return {protocolVersion:"2026-01-26",hostCapabilities:{}};
      assert.equal(req.method,"tools/call");
      calls.push(req.params);
      return (await rpc(req.method,{...req.params,_meta:{threadId:current}})).result;
    });
    await page.setContent('<style>*{margin:0;border:0}</style><iframe style="width:100%;height:100%"></iframe>');
    await page.evaluate(html=>{
      window.addEventListener("message",async e=>{
        if (!e.data?.id) return;
        const result=await window.respond(e.data);
        e.source.postMessage({id:e.data.id,result,jsonrpc:"2.0"},"*");
      });
      document.querySelector("iframe").srcdoc=html;
    },html);
    const f=page.frameLocator("iframe");
    const el=s=>f.locator("#"+s);
    const capture=async index=>{
      if(process.env.PANEL_FRAMES)
        await page.screenshot({path:path.join(process.env.PANEL_FRAMES, index+".png")});
    };
    await el("draft").fill("看7天日志");
    assert.equal(await el("draft").evaluate(el=>getComputedStyle(el).boxSizing),"border-box");
    await capture(1);
    await el("suggest-next").click();
    assert(!await el("use-context").isChecked());
    assert.equal(calls.length,0);
    await el("enhance").click();
    await el("copy").waitFor({state:"visible"});
    await f.getByText("改写完成。").waitFor();
    await capture(2);
    await el("copy").click();
    assert.equal(await el("result").inputValue(),"请逐日列出最近 7 天的日志。");
    assert.equal(calls[0].arguments.threadId,undefined);
    assert.equal(calls[0].arguments.domain,"automatic");
    await el("apply-suggestion").click();
    assert.equal(await el("draft").inputValue(),"请逐日列出最近 7 天的日志。");
    await capture(3);
    await el("clear").click();
    await el("use-context").check();
    await f.getByText("已识别当前会话",{exact:false}).waitFor();
    assert.equal(await el("conversation").inputValue(),current);
    await el("suggest-next").click();
    await f.getByText("建议已生成。",{exact:false}).waitFor();
    assert.equal(calls.at(-1).arguments.useContext,true);
    assert.equal(calls.at(-1).arguments.expected,current);
    await el("apply-suggestion").click();
    assert.equal(await el("draft").inputValue(),"请验证输出是否按天排列。");
    await el("use-context").uncheck();
    current=null;
    await el("use-context").check();
    await f.getByText("无法识别当前会话",{exact:false}).waitFor();
    assert.equal(await el("conversation").inputValue(),"");
    await el("conversation").selectOption({label:"日志验收"});
    await el("enhance").click();
    await el("save-result").click();
    await el("template-name").fill("日志测试");
    await el("template-tags").fill("开发");
    await el("template-body").fill("查看 {{天数}} 天日志");
    await f.getByText("保存模板",{exact:true}).click();
    await el("library").waitFor({state:"hidden"});
    await el("use-context").uncheck();
    await el("clear").click();
    await el("open-library").click();
    const template=f.getByRole("button",{name:"日志测试",exact:true});
    await template.waitFor();
    await capture(4);
    await template.click();
    await f.locator("#library-variables textarea").fill("7");
    await capture(5);
    await el("use-template").click();
    await el("library").waitFor({state:"hidden"});
    assert.equal(await el("draft").inputValue(),"查看 7 天日志");
    await capture(6);
    await el("save-draft").click();
    await f.locator("#template-tag-picker option",{hasText:"开发"}).waitFor({state:"attached"});
    await el("close-library").click();
    assert(await f.locator("body").evaluate(b=>b.scrollWidth<=window.innerWidth));
    assert.deepEqual(errors,[]);
    if (process.env.PANEL_CAPTURE) await page.screenshot({path:process.env.PANEL_CAPTURE});
    console.log("PASS • iframe bridge, opt-in, auto/manual, preview, copy fallback, apply, clear, library, tags and 340px width");
  } finally {await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>{
  child.once("exit",()=>fs.rmSync(home,{recursive:true,force:true}));
  child.stdin.end();
});
