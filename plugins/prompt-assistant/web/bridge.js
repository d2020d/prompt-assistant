// MCP Apps bridge. Only the embedding parent can complete a request.
const bridge = (() => {
  const pending = new Map();
  let next = 0;
  let origin = "*";
  function send(packet) {
    window.parent.postMessage({jsonrpc: "2.0", ...packet}, origin);
  }
  window.addEventListener("message", event => {
    if (event.source !== window.parent || (origin !== "*" && event.origin !== origin)) return;
    const data = event.data;
    if (data?.jsonrpc !== "2.0") return;
    if (data.method === "ui/resource-teardown") {
      send({id: data.id, result: {}});
      return;
    }
    if (data.method || !pending.has(data.id)) return;
    if (origin === "*" && /^https?:/.test(event.origin)) origin = event.origin;
    const {finish} = pending.get(data.id);
    finish(data.error ? new Error("Codex 无法完成此请求，请重新打开面板。") : null, data.result);
  });

  function rpc(method, params, signal, timeout = 65000) {
    return new Promise((resolve, reject) => {
      const id = ++next;
      const abort = () => finish(new Error("已取消。"));
      const timer = setTimeout(() => finish(new Error("请求超时，请重新打开面板。")), timeout);
      function finish(error, value) {
        pending.delete(id);
        clearTimeout(timer);
        signal?.removeEventListener("abort", abort);
        if (error) reject(error);
        else resolve(value);
      }
      if (signal?.aborted) return abort();
      signal?.addEventListener("abort", abort, {once:true});
      pending.set(id, {finish});
      send({id, method, params});
    });
  }
  const ready = rpc("ui/initialize", {
    protocolVersion:"2026-01-26", appInfo:{name:"prompt-assistant",version:"__PROMPT_VERSION__"},
    appCapabilities:{availableDisplayModes:["inline","fullscreen"]}
  }, null, 10000).then(() => {
    send({method:"ui/notifications/initialized",params:{}});
    const observer = new ResizeObserver(() => {
      send({method:"ui/notifications/size-changed", params:{height:document.body.offsetHeight}});
    });
    observer.observe(document.body);
  });
  async function call(name, args, signal) {
    await ready;
    const reply = await rpc("tools/call", {name, arguments:args}, signal);
    if (reply?.isError) throw new Error(reply.content?.[0]?.text || "操作失败。");
    return reply.structuredContent ?? JSON.parse(reply.content[0].text);
  }
  return {ready, call};
})();
