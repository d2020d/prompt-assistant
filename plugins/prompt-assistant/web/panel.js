const draft = document.getElementById("draft");
const domain = document.getElementById("domain");
const enhance = document.getElementById("enhance");
const suggestNext = document.getElementById("suggest-next");
const suggestionActions = document.getElementById("suggestion-actions");
const applySuggestion = document.getElementById("apply-suggestion");
const clearButton = document.getElementById("clear");
const result = document.getElementById("result");
const resultLabel = document.getElementById("result-label");
const copy = document.getElementById("copy");
const saveDraftButton = document.getElementById("save-draft");
const saveResultButton = document.getElementById("save-result");
const count = document.getElementById("count");
const status = document.getElementById("status");
const model = document.getElementById("model");
const useContext = document.getElementById("use-context");
const contextControls = document.getElementById("context-controls");
const conversationFilter = document.getElementById("conversation-filter");
const conversation = document.getElementById("conversation");
const contextStatus = document.getElementById("context-status");

const segmenter = new Intl.Segmenter();
let activeRequest;
let showingSuggestion = false;
let resultContextCount = 0;
let conversationRequest;
let conversations = [];
let identified = null;
let ready = false;
useContext.checked = false;

const providerButton = document.getElementById("provider-open");
const providerDialog = document.getElementById("provider-dialog");
const providerForm = document.getElementById("provider-form");
const providerMode = document.getElementById("provider-mode");
const providerCustom = document.getElementById("provider-custom");
const providerURL = document.getElementById("provider-url");
const providerProtocol = document.getElementById("provider-protocol");
const providerModel = document.getElementById("provider-model");
const providerStatus = document.getElementById("provider-status");
const providerKey = document.getElementById("provider-key");
const providerTest = document.getElementById("provider-test");
const providerClose = document.getElementById("provider-close");
let providerTarget;
let providerLabel;
let configuring = false;

function displayProvider(settings) {
  providerTarget = settings.target;
  const custom = settings.provider === "custom";
  const label = custom ? settings.model : "跟随 Codex";
  providerLabel = custom ? settings.baseURL + " · " + settings.model + " · " + settings.protocol : "跟随 Codex · 本机 CLI 默认模型";
  providerButton.textContent = label + " ⌄";
  providerButton.title = "模型设置 · " + label;
  model.textContent = (custom ? settings.protocol === "chat" ? "Chat Completions" : "Responses"
    : "通过本机 Codex CLI 生成") + " · 不自动发送";
  document.getElementById("provider-notice").textContent =
    (custom ? "生成目标为 " + settings.baseURL + " · " + label + "。" : "生成会将草稿交给 Codex 模型。") +
    "开启参考后读取会话标题，生成时附带所选会话片段。";
}

function renderProviderForm() {
  const custom = providerMode.value === "custom";
  providerCustom.hidden = providerCustom.disabled = !custom;
  providerTest.hidden = !custom;
  document.getElementById("provider-default").hidden = custom;
  providerStatus.textContent = "";
}

async function configure(action) {
  if (configuring) return;
  const args = {action};
  if (action !== "read" && action !== "clear" && providerMode.value === "custom") {
    if (riskySetting(providerURL.value) || /[?#@]/.test(providerURL.value) ||
        !/^[a-zA-Z0-9.:/\[\]_-]+$/.test(providerURL.value) || riskySetting(providerModel.value)) {
      providerStatus.dataset.error = "true";
      providerStatus.textContent = "请移除地址或模型名中的凭据、查询参数或敏感内容。";
      return;
    }
  }
  if (action === "clear") {
    args.confirmed = true;
  } else if (action === "key" || action === "deleteKey") {
    if (action === "deleteKey") args.confirmed = true;
    if (!providerURL.reportValidity()) return;
    args.baseURL = providerURL.value;
  } else if (action !== "read") {
    if (!providerForm.reportValidity()) return;
    args.provider = providerMode.value;
    if (args.provider === "custom") {
      args.baseURL = providerURL.value;
      args.model = providerModel.value;
      args.protocol = providerProtocol.value;
    }
  }
  configuring = true;
  providerStatus.dataset.error = "false";
  providerStatus.textContent = {clear:"正在清除设置…",deleteKey:"请在系统窗口核对地址并确认删除。",read:"正在读取…", key:"请在 macOS 弹窗核对地址并输入密钥。", test:"正在测试…", save:"正在保存…"}[action];
  const controls = [...providerForm.querySelectorAll("input,select,button")];
  controls.forEach(control => control.disabled = true);
  try {
    const settings = await bridge.call("panel_settings", args);
    if (["read","save","clear","deleteKey"].includes(action)) {
      const changed = settings.target !== providerTarget;
      displayProvider(settings);
      if (changed || action === "clear" || action === "deleteKey") {
        useContext.checked = false;
        updateContext();
      }
      providerMode.value = settings.provider;
      providerURL.value = settings.baseURL;
      providerModel.value = settings.model;
      providerProtocol.value = settings.protocol;
      renderProviderForm();
      document.getElementById("reset-settings").open = false;
      if (action === "clear") providerStatus.textContent = "已清除设置，钥匙串密钥保留。";
      if (action === "deleteKey") providerStatus.textContent = "已移除此地址的本机密钥。";
      if (action === "save") {
        providerDialog.close();
        message(changed ? "模型设置已更新。会话参考已关闭。" : "模型设置已保存。");
      }
    } else {
      providerStatus.textContent = action === "test" ? "连接成功，已收到模型回复。" : "已保存此地址的密钥。";
    }
  } catch (error) {
    if (action === "read") {
      providerForm.reset();
      renderProviderForm();
    }
    providerStatus.dataset.error = "true";
    providerStatus.textContent = error.message;
  } finally {
    configuring = false;
    controls.forEach(control => control.disabled = false);
    refresh();
  }
}

providerButton.addEventListener("click", () => {
  providerDialog.showModal();
  configure("read");
});
providerDialog.addEventListener("cancel", event => { if (configuring) event.preventDefault(); });
providerClose.addEventListener("click", () => providerDialog.close());
providerMode.addEventListener("change", renderProviderForm);
providerCustom.addEventListener("input", () => { providerStatus.textContent = ""; });
document.getElementById("provider-delete").addEventListener("click", () => configure("deleteKey"));
document.getElementById("provider-clear").addEventListener("click", () => configure("clear"));
providerKey.addEventListener("click", () => configure("key"));
providerTest.addEventListener("click", () => configure("test"));
providerForm.addEventListener("submit", event => {
  event.preventDefault();
  configure("save");
});

function message(text, error = false) {
  status.textContent = text;
  status.dataset.error = error;
}

function refresh() {
  const length = [...segmenter.segment(draft.value.trim())].length;
  count.textContent = `${length} / 4000`;
  enhance.textContent = activeRequest?.mode === "enhance" ? "取消" : "增强";
  suggestNext.textContent = activeRequest?.mode === "suggest" ? "取消建议" : "建议下一句";
  providerButton.disabled = !ready || Boolean(activeRequest);
  const needsConversation = useContext.checked && !conversation.value;
  enhance.disabled = activeRequest ? activeRequest.mode !== "enhance"
    : !ready || !providerTarget || length < 2 || length > 4000 || needsConversation;
  suggestNext.disabled = !ready || !providerTarget || activeRequest?.mode === "enhance";
  clearButton.disabled = !draft.value && !result.value && !activeRequest;
  resultLabel.textContent = showingSuggestion ? "下一句建议" : "改写结果";
  result.placeholder = showingSuggestion ? "建议生成后会显示在这里" : "改写后的文本会显示在这里";
  suggestionActions.hidden = !result.value;
  applySuggestion.textContent = draft.value ? "替换面板草稿" : "填入面板草稿";
  saveDraftButton.disabled = length === 0;
  saveResultButton.disabled = !result.value;
  copy.disabled = !result.value;
}

function reset() {
  activeRequest?.controller.abort();
  activeRequest = undefined;
  result.value = "";
  resultContextCount = 0;
  showingSuggestion = false;
  if (ready) message("");
  refresh();
}

async function loadSettings() {
  try {
    await bridge.ready;
    for (const [id, label] of Object.entries({
      automatic:"自动选择", general:"通用", development:"代码开发", research:"调研分析", commerce:"商品运营"
    })) domain.add(new Option(label, id));
    domain.disabled = false;
    useContext.disabled = false;
    ready = true;
    try {
      displayProvider(await bridge.call("panel_settings", {action:"read"}));
      message("");
    } catch (error) {
      message(error.message + " 请打开「模型设置」检查。", true);
    }
  } catch {
    message("请从 Codex 打开面板，或在对话中使用 $prompt-assistant。", true);
  }
  refresh();
}

function showConversations() {
  const query = conversationFilter.value.trim().normalize("NFKC").toLocaleLowerCase();
  const matches = conversations.filter(item => item.title.normalize("NFKC").toLocaleLowerCase().includes(query));
  conversation.replaceChildren(new Option("请选择会话", ""));
  for (const item of matches) conversation.add(new Option(item.title, item.id));
  conversation.disabled = matches.length === 0;
  contextStatus.textContent = query
    ? (matches.length ? `找到 ${matches.length} 个会话，请选择。` : "没有匹配的会话，请换个关键词。")
    : (conversations.length ? "显示最近更新的最多 50 个本机会话。" : "未找到本机会话。");
  reset();
}

const loadRecent = document.getElementById("load-recent");
async function updateContext(recent = false) {
  loadRecent.hidden = true;
  conversationFilter.hidden = conversationFilter.labels[0].hidden = true;
  reset();
  conversationRequest?.abort();
  conversationRequest = undefined;
  conversations = [];
  identified = null;
  conversationFilter.value = "";
  conversationFilter.disabled = true;
  conversation.replaceChildren(new Option("请选择会话", ""));
  conversation.disabled = true;
  contextControls.hidden = !useContext.checked;
  contextStatus.textContent = "";
  refresh();
  if (!useContext.checked) return;

  const controller = new AbortController();
  conversationRequest = controller;
  contextStatus.textContent = recent ? "正在读取本机会话列表…" : "正在识别当前会话…";
  try {
    const payload = await bridge.call("panel_context", {useContext:true,recent}, controller.signal);
    if (conversationRequest !== controller) return;
    loadRecent.hidden = !payload.currentOnly;
    conversationFilter.hidden = conversationFilter.labels[0].hidden = payload.currentOnly;
    conversations = payload.conversations;
    identified = payload.active;
    conversationFilter.disabled = conversations.length === 0;
    showConversations();
    if (identified) {
      conversation.value = identified;
      contextStatus.textContent = "已识别当前会话，可手动切换。";
    } else if (conversations.length) {
      contextStatus.textContent = "无法识别当前会话，请手动选择。";
    }
  } catch (error) {
    if (conversationRequest === controller) contextStatus.textContent = error.message;
  } finally {
    if (conversationRequest === controller) {
      conversationRequest = undefined;
      refresh();
    }
  }
}

const review = document.getElementById("review");
const reviewDraft = document.getElementById("review-draft");
const reviewItems = document.getElementById("review-items");
const reviewCount = document.getElementById("review-count");
const sendReview = document.getElementById("review-send");
const patterns = __PRIVACY_RULES__.map(rule => new RegExp(rule, "gi"));
const mask = value => patterns.reduce((text, rule) => text.replace(rule, "[已遮蔽]"), value);

function riskySetting(value) {
  return mask(value) !== value ||
    /(?:^|[\/.:@_-])(?:[a-f0-9]{32,}|[a-zA-Z0-9]{40,})(?:$|[/.])/i.test(value);
}

async function confirmRequest(args, signal) {
  const isSuggestion = args.mode === "suggest";
  const snapshot = args.useContext ? await bridge.call("panel_review", {
    mode:args.mode, target:args.target, useContext:true, threadId:args.threadId,
    ...(args.expected ? {expected:args.expected} : {})
  },signal) : {items:[]};
  if (signal.aborted) return false;
  const {items} = snapshot;
  reviewDraft.parentElement.hidden = isSuggestion;
  reviewDraft.value = isSuggestion ? "" : mask(args.draft.trim());
  document.getElementById("review-target").textContent = providerLabel;
  document.getElementById("review-thread").textContent = args.useContext ?
    "参考会话 · " + conversation.selectedOptions[0].text : "未使用会话历史";
  reviewItems.replaceChildren();
  const checks = items.map(item => {
    const row = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = true;
    const text = document.createElement("span");
    text.textContent = item.text;
    row.append(input, item.role === "user" ? "用户" : "助手",text);
    reviewItems.append(row);
    return input;
  });
  function selected() {
    return checks.flatMap((el,i) => el.checked ? [i] : []);
  }
  function update() {
    const chosen = selected();
    const hasUser = chosen.some(i=>items[i].role==="user");
    const chars = [...reviewDraft.value.trim()].length;
    const warn = isSuggestion && !hasUser;
    const masked = [reviewDraft.value,...chosen.map(i=>items[i].text)].some(v=>v.includes("[已遮蔽]"));
    reviewCount.textContent = warn ? "请至少保留一条用户消息。" :
      (masked ? "已遮蔽疑似敏感信息。 " : "") + (args.useContext ? "已选 "+chosen.length+" / "+items.length+" 个片段" : "仅发送本次草稿和改写规则");
    sendReview.disabled = warn || (!isSuggestion && (chars<2 || chars>4000));
  }
  reviewItems.onchange = update;
  reviewDraft.oninput = update;
  update();
  review.showModal();
  review.scrollTop = 0;
  return new Promise(resolve => {
    function finish(ok) {
      signal.removeEventListener("abort", cancel);
      review.close();
      reviewDraft.value = "";
      reviewItems.replaceChildren();
      review.oncancel = sendReview.onclick = reviewItems.onchange = reviewDraft.oninput = null;
      document.getElementById("review-cancel").onclick = null;
      resolve(ok);
    }
    const cancel = () => finish(false);
    review.oncancel = e => { e.preventDefault(); cancel(); };
    signal.addEventListener("abort",cancel,{once:true});
    document.getElementById("review-cancel").onclick = cancel;
    sendReview.onclick = () => {
      const masked = mask(reviewDraft.value);
      if (masked !== reviewDraft.value) {
        reviewDraft.value = masked;
        update();
        reviewCount.textContent = "已遮蔽新输入的敏感信息，请再次确认。";
        return;
      }
      if (!isSuggestion) args.draft = masked.trim();
      if (args.useContext) {
        args.review = snapshot.review;
        args.include = selected();
      }
      finish(true);
    };
  });
}

async function runPrompt(mode) {
  const suggesting = mode === "suggest";
  if (activeRequest) {
    if (activeRequest.mode !== mode) return;
    reset();
    message(suggesting ? "已取消建议。" : "已取消增强。");
    return;
  }
  if (suggesting ? suggestNext.disabled : enhance.disabled) return;
  if (suggesting && !useContext.checked) {
    message("建议需要会话内容。请先打开「参考当前会话」。");
    useContext.focus();
    return;
  }
  if (suggesting && !conversation.value) {
    if (!conversation.disabled) conversation.focus();
    message("请先选择要参考的 Codex 会话。");
    return;
  }
  const controller = new AbortController();
  const request = { mode, controller };
  activeRequest = request;
  result.value = "";
  resultContextCount = 0;
  showingSuggestion = suggesting;
  message("正在准备预览，尚未发送给模型。");
  refresh();
  try {
    const args = suggesting ? {mode} : {mode, draft:draft.value, domain:domain.value};
    args.target = providerTarget;
    if (useContext.checked) {
      args.useContext = true;
      args.threadId = conversation.value;
      if (identified) args.expected = identified;
    }
    if (!await confirmRequest(args, controller.signal) || controller.signal.aborted) {
      if (activeRequest === request) message("已返回，未发送给模型。");
      return;
    }
    message(suggesting ? "正在根据会话建议下一句…" : "正在增强…");
    const payload = await bridge.call("panel_generate", args, controller.signal);
    if (activeRequest !== request) return;
    result.value = payload.result;
    if (suggesting) {
      resultContextCount = payload.contextCount;
      message("建议已生成。可以填入草稿、复制或保存。");
      return;
    }
    resultContextCount = payload.contextCount;
    const summary = payload.unchanged ? "原草稿已足够清楚。" : "改写完成。";
    const context = useContext.checked ? `带入了 ${payload.contextCount} 条用户消息片段。` : "";
    message(summary + context);
  } catch (error) {
    if (activeRequest === request) message(error.message || "生成失败，请重试。", true);
  } finally {
    if (activeRequest === request) {
      activeRequest = undefined;
      refresh();
    }
  }
}

async function copyResult() {
  if (!result.value) return;
  try {
    await navigator.clipboard.writeText(result.value);
    message("已复制，请粘贴到 Codex 输入框。系统可能保留剪贴板历史。");
  } catch {
    result.focus();
    result.select();
    message("已选中文本，按 ⌘C 复制。系统可能保留剪贴板历史。");
  }
}

draft.addEventListener("input", reset);
domain.addEventListener("change", reset);
useContext.addEventListener("change", () => updateContext());
loadRecent.addEventListener("click", () => updateContext(true));
conversationFilter.addEventListener("input", showConversations);
conversation.addEventListener("change", reset);
enhance.addEventListener("click", () => runPrompt("enhance"));
suggestNext.addEventListener("click", () => runPrompt("suggest"));
applySuggestion.addEventListener("click", () => {
  if (!result.value) return;
  draft.value = result.value;
  reset();
  draft.focus();
  message("已填入面板草稿。");
});
clearButton.addEventListener("click", () => {
  draft.value = "";
  reset();
  draft.focus();
});
copy.addEventListener("click", copyResult);
draft.addEventListener("keydown", event => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter" && !event.isComposing) {
    event.preventDefault();
    if (!activeRequest) runPrompt("enhance");
  }
});
loadSettings();
