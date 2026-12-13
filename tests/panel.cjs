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
server.providers.credentials.keychain = lambda base: 'synthetic-token'
server.providers.credentials.enter_key = lambda base: None
def custom(config, instructions, payload):
    if config['model']=='bad-model': raise ValueError('API 返回 HTTP 401，请检查 API Key。')
    if payload.get('draft') == 'OK': return 'OK'
    return '自定义改写' if 'draft' in payload else '自定义建议'
server.providers.generate = custom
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
  const {tools}=(await rpc("tools/list",{})).result;
  const uri=tools.find(t=>t.name==="open_panel")._meta.ui.resourceUri;
  const html=(await rpc("resources/read",{uri})).result.contents[0].text;
  const version=JSON.parse(fs.readFileSync(path.join(folder,"plugin.json"),"utf8")).version;
  assert.equal(uri,"ui://prompt-assistant/"+version+"/panel.html");
  assert(html.includes("Codex · "+version));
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
    await el("open-library").click();
    await f.locator(".library-empty").waitFor();
    await el("new-template").click();
    await el("template-name").fill("临时模板");
    await el("template-body").fill("测试新建和删除");
    await f.getByText("保存模板",{exact:true}).click();
    await f.locator("summary").click();
    await f.locator(".template-menu button",{hasText:"删除"}).click();
    await el("delete-template").click();
    await f.locator(".library-empty").waitFor();
    await el("close-library").click();
    const openSettings=async()=>{
      await el("provider-open").click();
      await f.locator("#provider-mode:enabled").waitFor();
    };
    assert.match(await el("provider-open").innerText(),/跟随 Codex/);
    await el("draft").fill("仅保留这条草稿");
    await el("use-context").check();
    await f.getByText("已识别当前会话",{exact:false}).waitFor();
    await openSettings();
    assert.equal(await el("provider-mode").inputValue(),"codex");
    await el("provider-mode").selectOption("custom");
    await el("provider-url").fill("http://example.com/v1");
    await el("provider-model").fill("demo-model");
    await el("provider-test").click();
    await f.getByText("远程 API 请使用 HTTPS",{exact:false}).waitFor();
    await el("provider-url").fill("https://example.com/v1");
    await el("provider-key").click();
    await f.getByText("已保存此地址的密钥。").waitFor();
    assert.deepEqual(calls.at(-1).arguments,{action:"key",baseURL:"https://example.com/v1"});
    await el("provider-protocol").selectOption("responses");
    await el("provider-test").click();
    await f.getByText("连接成功，已收到模型回复。").waitFor();
    assert(!JSON.stringify(calls.at(-1)).includes("仅保留这条草稿"));
    assert(!JSON.stringify(calls).includes("synthetic-token"));
    await page.setViewportSize({width:320,height:680});
    assert(await el("provider-dialog").evaluate(n=>n.scrollWidth<=n.clientWidth));
    await capture("settings");
    await el("provider-save").click();
    await el("provider-dialog").waitFor({state:"hidden"});
    assert(!await el("use-context").isChecked());
    assert.equal(await el("draft").inputValue(),"仅保留这条草稿");
    assert.match(await el("provider-notice").innerText(),/example.com/);
    await el("enhance").click();
    await f.getByText("改写完成。").waitFor();
    assert.equal(await el("result").inputValue(),"自定义改写");
    await el("use-context").check();
    await f.getByText("已识别当前会话",{exact:false}).waitFor();
    await el("suggest-next").click();
    await f.getByText("建议已生成。",{exact:false}).waitFor();
    assert.equal(await el("result").inputValue(),"自定义建议");
    await openSettings();
    assert.equal(await el("provider-model").inputValue(),"demo-model");
    await el("provider-model").fill("bad-model");
    await el("provider-save").click();
    await el("enhance").click();
    await f.getByText("API 返回 HTTP 401",{exact:false}).waitFor();
    assert.equal(await el("draft").inputValue(),"仅保留这条草稿");
    assert.equal(await el("result").inputValue(),"");
    await openSettings();
    await el("provider-mode").selectOption("codex");
    await el("provider-save").click();
    await el("provider-dialog").waitFor({state:"hidden"});
    assert.match(await el("provider-open").innerText(),/跟随 Codex/);
    await el("clear").click();
    await page.setViewportSize({width:340,height:820});
    calls.length=0;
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
    async function seed(name,body,tags="",pinned=false) {
      const saved=await rpc("tools/call",{name:"save_template",arguments:{name,body,tags,pinned}});
      assert(!saved.error && !saved.result.isError);
    }
    await seed("翻译成英文","保留术语和原有段落，翻译成自然流畅的英文。");
    await seed("会议纪要","提炼讨论结论，列出待办事项、负责人和截止时间。","办公，写作，会议");
    await seed("排查接口异常","根据请求记录定位故障，列出受影响的接口及时间段。区分客户端、服务端和网络问题，逐一说明判断依据。如有重试，请核对是否产生了重复操作。找出超时的根本原因，列出验证步骤。","开发，排查");
    await seed("周报整理","把 {{本周进展}} 整理成周报，分为成果、问题与下周计划。","写作，办公",true);
    await seed("代码审查","审查当前改动，按严重程度列出问题、影响和修复建议。","开发，质量",true);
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
    const open=async()=>{
      await el("open-library").click();
      await template.waitFor();
    };
    const search=el("library-search"), rows=f.locator(".template-row"), count=el("library-count");
    const filter=key=>f.locator('[data-filter="'+key+'"]');
    const assertFit=async()=> {
      for (const id of ["library","library-browse","library-entries"]) {
        assert(await el(id).evaluate(n=>n.scrollWidth<=n.clientWidth),id+" overflowed");
      }
    };
    await open();
    await filter("recent").click();
    assert.equal(await count.innerText(),"1 条");
    await el("library-ready").check();
    await f.getByText("查看全部",{exact:true}).click();
    assert.equal(await count.innerText(),"6 条");
    await filter("pinned").click();
    assert.equal(await rows.count(),2);
    await f.locator(".template-tags button",{hasText:"开发"}).click();
    assert.equal(await rows.count(),1);
    await filter("all").click();
    assert.equal(await rows.count(),3);
    await el("library-ready").check();
    assert.equal(await rows.count(),2);
    await search.fill("开发 超时");
    assert.equal(await rows.count(),1);
    assert.equal(await f.locator(".template-excerpt mark").innerText(),"超时");
    await page.setViewportSize({width:320,height:560});
    await page.emulateMedia({colorScheme:"dark"});
    await assertFit();
    await capture("search");
    await search.press("Enter");
    assert.equal(await el("use-template").innerText(),"替换草稿");
    assert.equal(await el("draft").inputValue(),"查看 7 天日志");
    await page.keyboard.press("Escape");
    assert.equal(await search.inputValue(),"开发 超时");
    assert.equal(await rows.count(),1);
    await el("library-reset").click();
    await el("library-tag").selectOption({label:"未分类"});
    assert.equal(await rows.count(),1);
    await el("library-reset").click();
    await f.getByRole("button",{name:"展开全部标签"}).click();
    assert(await f.locator(".template-tags button",{hasText:"会议"}).isVisible());
    await search.fill("日志");
    await search.dispatchEvent("keydown",{key:"Enter",isComposing:true});
    assert(await search.isVisible());
    await search.press("ArrowDown");
    assert(await template.evaluate(n=>document.activeElement===n));
    await page.keyboard.press("Enter");
    await f.locator("#library-use [data-library-back]").click();
    assert.equal(await search.inputValue(),"日志");
    await el("library-reset").click();
    await f.locator("summary").first().click();
    await f.locator(".template-menu[open] button",{hasText:"取消置顶"}).click();
    await f.locator("#library:not([aria-busy]) .template-link").first().waitFor();
    await filter("pinned").click();
    assert.equal(await rows.count(),1);
    await el("library-reset").click();
    await el("library-entries").evaluate(n=>n.scrollTop=n.scrollHeight);
    const scroll=()=>el("library-entries").evaluate(n=>n.scrollTop);
    const before=await scroll();
    assert(before>0);
    await rows.last().locator(".template-link").click();
    await f.locator("#library-use [data-library-back]").click();
    assert.equal(await scroll(),before);
    await capture("dark");
    await el("close-library").click();
    await el("clear").click();
    await seed("检查格式","请检查表格格式。","质量");
    await seed("检查","保留原格式。","质检");
    await seed("一般检查","比较本次结果与预期。","检查",true);
    await seed("特殊字符","查找 <b> [.*] 的原文。","符号");
    for (let n=0;n<45;n++) await seed("长模板 "+n,"测试内容");
    await page.setViewportSize({width:320,height:680});
    await page.emulateMedia({colorScheme:"light"});
    await open();
    assert.equal(await rows.count(),50);
    await el("library-compact").click();
    await assertFit();
    const fullRows=await el("library-entries").evaluate(list=>{
      const bounds=list.getBoundingClientRect();
      return [...list.children].filter(n=>{
        const r=n.getBoundingClientRect();
        return r.top>=bounds.top && r.bottom<=bounds.bottom;
      }).length;
    });
    assert(fullRows>=7);
    console.log("Compact rows at 320x680",fullRows);
    await capture("compact");
    await el("library-compact").click();
    await page.setViewportSize({width:720,height:740});
    await f.locator(".library-more button").click();
    assert.equal(await rows.count(),55);
    await search.fill("[.*]");
    assert.equal(await f.locator(".template-excerpt mark").innerText(),"[.*]");
    assert.equal(await f.locator(".template-excerpt b").count(),0);
    await search.fill("检查");
    assert.deepEqual(await f.locator(".template-link strong").allTextContents(),["检查","检查格式","一般检查"]);
    await assertFit();
    await capture("wide");
    await search.press("Enter");
    await el("library").waitFor({state:"hidden"});
    assert.equal(await el("draft").inputValue(),"保留原格式。");
    assert.deepEqual(errors,[]);
    if (process.env.PANEL_CAPTURE) await page.screenshot({path:process.env.PANEL_CAPTURE});
    console.log("PASS • iframe bridge, opt-in, auto/manual, preview, copy fallback, apply, clear, library, tags, filtering, keyboard, pagination and responsive layout");
  } finally {await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>{
  child.once("exit",()=>fs.rmSync(home,{recursive:true,force:true}));
  child.stdin.end();
});
