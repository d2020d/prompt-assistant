{
  const dialog = document.getElementById("library");
  const browse = document.getElementById("library-browse");
  const search = document.getElementById("library-search");
  const filters = [...document.querySelectorAll("#library-filters [data-filter]")];
  const list = document.getElementById("library-entries");
  const use = document.getElementById("library-use");
  const variables = document.getElementById("library-variables");
  const preview = document.getElementById("library-preview");
  const replace = document.getElementById("library-replace");
  const useButton = document.getElementById("use-template");
  const edit = document.getElementById("library-edit");
  const nameInput = document.getElementById("template-name");
  const tags = document.getElementById("template-tags");
  const tagPicker = document.getElementById("template-tag-picker");
  const tagChips = document.getElementById("template-tag-chips");
  const addTag = document.getElementById("add-template-tag");
  const body = document.getElementById("template-body");
  const pinned = document.getElementById("template-pinned");
  const update = document.getElementById("update-template");
  const conflictNote = document.getElementById("template-conflict");
  const remove = document.getElementById("library-delete");
  const feedback = document.getElementById("library-status");
  const close = document.getElementById("close-library");
  let items = [];
  let visibleItems = [];
  let filter = "all";
  let tagChoices = [];
  let selectedTags = [];
  let tagRequest;
  let selected;
  let conflict;
  let busy = false;

  function show(section) {
    tagRequest?.abort();
    returnFocus = dialog.open && !browse.hidden && section !== browse ? document.activeElement : null;
    if (returnFocus) scrollPosition = list.scrollTop;
    create.hidden = section !== browse;
    for (const view of [browse, use, edit, remove]) view.hidden = view !== section;
    feedback.textContent = "";
  }

  async function perform(task) {
    if (busy) return;
    busy = true;
    dialog.setAttribute("aria-busy", "true");
    try {
      await task();
    } catch (error) {
      feedback.textContent = error.message;
    } finally {
      busy = false;
      dialog.removeAttribute("aria-busy");
    }
  }

  async function request(action, fields = {}, signal) {
    const data = await bridge.call("panel_library", {action, ...fields}, signal);
    return action === "list" ? data.items : data;
  }

  const normalize = value => value.trim().normalize("NFKC").toLocaleLowerCase();
  const splitTags = value => value.split(/[,，、;；]+/u).map(tag => tag.trim()).filter(Boolean);

  function uniqueTags(labels) {
    const unique = new Map();
    for (const tag of labels) {
      const key = normalize(tag);
      if (!unique.has(key)) unique.set(key, tag);
    }
    return [...unique.values()];
  }

  function renderTagOptions(emptyLabel = "暂无可选标签") {
    const used = new Set(selectedTags.map(normalize));
    const available = tagChoices.filter(tag => !used.has(normalize(tag)));
    tagPicker.replaceChildren(new Option(available.length ? "选择已有标签" : emptyLabel, ""));
    for (const tag of available) tagPicker.add(new Option(tag, tag));
    tagPicker.disabled = available.length === 0;
  }

  function renderTagChips() {
    tagChips.replaceChildren(...selectedTags.map((tag, index) => {
      const chip = button(`${tag} ×`, () => {
        selectedTags.splice(index, 1);
        renderTagChips();
        (tagChips.children[index] ?? tags).focus();
      }, "tag-chip");
      chip.setAttribute("aria-label", `移除标签 ${tag}`);
      return chip;
    }));
    addTag.disabled = splitTags(tags.value).length === 0;
    if (!tagRequest) renderTagOptions();
  }

  function addTypedTags() {
    selectedTags = uniqueTags([...selectedTags, ...splitTags(tags.value)]);
    tags.value = "";
    renderTagChips();
    tags.focus();
  }

  async function loadTags() {
    const controller = new AbortController();
    tagRequest = controller;
    tagChoices = [];
    renderTagOptions("正在读取已有标签…");
    try {
      const entries = await request("list", {}, controller.signal);
      if (controller.signal.aborted) return;
      tagChoices = uniqueTags(entries.flatMap(({ entry }) => splitTags(entry.tags)))
        .sort((a, b) => a.localeCompare(b, "zh-CN"));
      renderTagOptions();
    } catch {
      if (!controller.signal.aborted) renderTagOptions("已有标签读取失败");
    } finally {
      if (tagRequest === controller) tagRequest = undefined;
    }
  }

  function button(label, onClick, className = "") {
    const element = document.createElement("button");
    element.type = "button";
    element.textContent = label;
    element.className = className;
    element.addEventListener("click", () => {
      if (!busy) onClick();
    });
    return element;
  }

  const tagFilter = document.getElementById("library-tag");
  const ready = document.getElementById("library-ready");
  const count = document.getElementById("library-count");
  const compact = document.getElementById("library-compact");
  const clearFilters = document.getElementById("library-reset");
  const create = document.getElementById("new-template");
  const pageSize = 50;
  let returnFocus;
  let scrollPosition = 0;

  function indexTemplate(item) {
    const {name, tags, body} = item.entry;
    const labels = uniqueTags(splitTags(tags));
    return {...item, labels, keys: labels.map(normalize), title: normalize(name), text: normalize(body)};
  }

  function populateTags() {
    const previous = tagFilter.value;
    const labels = uniqueTags(items.flatMap(item => item.labels)).sort((a,b) => a.localeCompare(b, "zh-CN"));
    tagFilter.replaceChildren(new Option("全部标签", ""));
    for (const label of labels) tagFilter.add(new Option(label, "#" + normalize(label)));
    if (items.some(item => !item.labels.length)) tagFilter.add(new Option("未分类", "untagged"));
    tagFilter.value = previous;
    if (tagFilter.selectedIndex < 0) tagFilter.selectedIndex = 0;
  }

  // Require every word, allowing different words to match different fields.
  function relevance(item, query, words) {
    if (item.title === query) return Infinity;
    let score = 0;
    for (const word of words) {
      if (item.title.startsWith(word)) score += 8;
      else if (item.title.includes(word)) score += 6;
      else if (item.keys.includes(word)) score += 4;
      else if (item.keys.some(key => key.includes(word))) score += 2;
      else if (item.text.includes(word)) score += 1;
      else return -1;
    }
    return score;
  }

  // Never insert template or search text as HTML or a regular expression.
  function highlight(node, value, words, excerpt = false) {
    const text = words.length ? value.normalize("NFKC") : value;
    const key = text.toLocaleLowerCase();
    let start = 0;
    let limit = excerpt ? Math.min(text.length, 160) : text.length;
    while (words.length && start < limit) {
      let next = -1, length = 0;
      for (const word of words) {
        const at = key.indexOf(word, start);
        if (at >= 0 && (next < 0 || at < next || (at === next && word.length > length))) {
          next = at;
          length = word.length;
        }
      }
      if (next < 0) break;
      if (excerpt && start === 0 && next > 12) {
        start = next - 10;
        if (/[\uDC00-\uDFFF]/.test(text[start])) start--;
        node.append("…");
        limit = start + 160;
      }
      if (next >= limit) break;
      const mark = document.createElement("mark");
      mark.textContent = text.slice(next, next + length);
      node.append(text.slice(start, next), mark);
      start = next + length;
    }
    node.append(text.slice(start, limit));
    if (limit < text.length) node.append("…");
  }

  function templateRow(item, words) {
    const {entry, labels} = item;
    const row = document.createElement("li");
    row.className = "template-row";
    const label = button("", () => selectTemplate(item), "template-link");
    label.setAttribute("aria-label", entry.name);
    label.title = entry.name;
    label.setAttribute("aria-description", [entry.pinned ? "已置顶" : "", labels.join("、"), entry.body.slice(0, 90)].filter(Boolean).join("，"));
    const title = document.createElement("strong");
    if (entry.pinned) {
      const pin = document.createElement("span");
      pin.className = "template-pin";
      pin.title = "已置顶";
      title.append(pin);
    }
    highlight(title, entry.name, words);
    const action = document.createElement("span");
    action.className = "template-action";
    action.textContent = item.variables.length ? "填 " + item.variables.length + " 项" : draft.value ? "预览" : "使用";
    const excerpt = document.createElement("span");
    excerpt.className = "template-excerpt";
    highlight(excerpt, entry.body.replace(/\s+/gu, " ").trim(), words, true);
    label.append(title, action, excerpt);
    row.append(label);
    if (labels.length) {
      const chips = document.createElement("div");
      chips.className = "template-tags";
      const priority = tag => tagFilter.value === "#" + normalize(tag) ? 2 :
        Number(words.some(word => normalize(tag).includes(word)));
      const sorted = [...labels].sort((a, b) => priority(b) - priority(a));
      for (const tag of sorted) {
        const value = "#" + normalize(tag);
        const chip = button("", () => {
          tagFilter.value = tagFilter.value === value ? "" : value;
          renderList();
          search.focus();
        });
        highlight(chip, tag, words);
        chip.setAttribute("aria-pressed", String(tagFilter.value === value));
        chip.hidden = chips.children.length >= 2;
        chip.title = "筛选标签 " + tag;
        chips.append(chip);
      }
      if (sorted.length > 2) {
        const more = button("+" + (sorted.length - 2), () => {
          more.remove();
          for (const chip of chips.children) chip.hidden = false;
          chips.children[2].focus();
        });
        more.title = sorted.slice(2).join("、");
        more.setAttribute("aria-label", "展开全部标签");
        chips.append(more);
      }
      row.append(chips);
    }
    const actions = document.createElement("details");
    actions.className = "template-menu";
    const menu = document.createElement("summary");
    menu.textContent = "•••";
    menu.setAttribute("aria-label", "更多操作 " + entry.name);
    menu.title = "更多操作";
    const erase = button("删除", () => openDelete(entry));
    erase.setAttribute("aria-label", "删除 " + entry.name);
    const change = button("编辑", () => openEdit(entry));
    change.setAttribute("aria-label", "编辑 " + entry.name);
    actions.append(menu, button("查看详情", () => openUse(item)), button(entry.pinned ? "取消置顶" : "置顶", () => perform(async () => {
      const {name, tags, body, pinned} = entry;
      const reply = await request("save", {...version(entry), name, tags, body, pinned: !pinned});
      if (reply.conflict) throw new Error("模板已发生变化，请重新打开提示词库。");
      await openBrowse();
    })), change, erase);
    row.append(actions);
    return row;
  }

  function appendPage(words, offset = 0) {
    const rows = visibleItems.slice(offset, offset + pageSize).map(item => templateRow(item, words));
    list.append(...rows);
    if (offset + pageSize < visibleItems.length) {
      const next = document.createElement("li");
      next.className = "library-more";
      next.append(button("显示更多", () => {
        next.remove();
        appendPage(words, offset + pageSize);
        list.children[offset + pageSize].querySelector(".template-link").focus();
      }));
      list.append(next);
    }
  }

  function clearSelection() {
    search.value = "";
    tagFilter.value = "";
    ready.checked = false;
    selectFilter("all");
  }

  function resetFilters() {
    clearSelection();
    feedback.textContent = "";
    renderList();
    search.focus();
  }

  function renderList() {
    const query = normalize(search.value);
    const words = [...new Set(query.split(/\s+/u).filter(Boolean))];
    const tag = tagFilter.value;
    const matches = [];
    for (const item of items) {
      if (filter === "pinned" && !item.entry.pinned) continue;
      if (filter === "recent" && !item.entry.lastUsed) continue;
      if (tag === "untagged" ? item.labels.length : tag && !item.keys.includes(tag.slice(1))) continue;
      if (ready.checked && item.variables.length) continue;
      const score = relevance(item, query, words);
      if (score >= 0) matches.push({item, score});
    }
    matches.sort((a, b) => b.score - a.score ||
      (filter === "recent" ? b.item.entry.lastUsed - a.item.entry.lastUsed : 0));
    visibleItems = matches.map(match => match.item);
    clearFilters.hidden = !(query || tag || ready.checked || filter !== "all");
    count.textContent = visibleItems.length + " 条";
    list.replaceChildren();
    list.scrollTop = 0;
    appendPage(words);
    if (!visibleItems.length) {
      const empty = document.createElement("li");
      empty.className = "library-empty";
      if (!items.length) empty.append("还没有提示词", button("新建提示词", () => openEdit()));
      else {
        const reason = query || tag || ready.checked ? "没有符合条件的提示词" :
          filter === "pinned" ? "还没有置顶提示词" : "还没有使用记录";
        empty.append(reason, button("查看全部", resetFilters));
      }
      list.append(empty);
    }
  }

  async function openBrowse() {
    show(browse);
    list.replaceChildren();
    items = [];
    visibleItems = [];
    count.textContent = "";
    feedback.textContent = "正在读取提示词…";
    search.focus();
    items = (await request("list")).map(indexTemplate);
    populateTags();
    renderList();
    feedback.textContent = "";
  }

  function backToList() {
    if (!returnFocus) {
      clearSelection();
      perform(openBrowse);
      return;
    }
    const focus = returnFocus;
    show(browse);
    list.scrollTop = scrollPosition;
    focus.focus({preventScroll:true});
  }

  function selectTemplate(item) {
    if (item.variables.length || draft.value) {
      openUse(item);
    } else {
      perform(() => insertTemplate(item.entry, {}));
    }
  }

  function openUse({ entry, variables: names }) {
    selected = entry;
    show(use);
    document.getElementById("library-template").textContent = entry.name;
    variables.replaceChildren();
    for (const name of names) {
      const label = document.createElement("label");
      label.textContent = name;
      const input = document.createElement("textarea");
      input.name = name;
      input.rows = 2;
      input.required = true;
      label.append(input);
      variables.append(label);
    }
    updatePreview();
    document.getElementById("library-invocation").textContent =
      [`$prompt-assistant 用「${entry.name}」`, ...names.map(name => `${name} ［填写${name}］`)].join("，");
    replace.hidden = !draft.value;
    useButton.textContent = draft.value ? "替换草稿" : "填入原草稿";
    (variables.querySelector("textarea") ?? useButton).focus();
  }

  function updatePreview() {
    const values = new FormData(use);
    preview.textContent = selected.body.replace(/\{\{([^{}\r\n]+)\}\}/gu, (match, name) => {
      const value = values.get(name.trim());
      return value?.trim() ? value : match;
    });
  }

  function openEdit(entry, source = "", contextCount = 0) {
    selected = entry;
    conflict = undefined;
    update.hidden = true;
    conflictNote.hidden = true;
    show(edit);
    nameInput.value = entry?.name ?? "";
    selectedTags = uniqueTags(splitTags(entry?.tags ?? ""));
    tags.value = "";
    loadTags();
    renderTagChips();
    body.value = entry?.body ?? source;
    pinned.checked = entry?.pinned ?? false;
    document.getElementById("template-context").hidden = contextCount === 0;
    nameInput.focus();
  }

  function openDelete(entry) {
    selected = entry;
    show(remove);
    document.getElementById("library-delete-question").textContent = `删除「${entry.name}」？`;
    remove.querySelector("[data-library-back]").focus();
  }

  function version(entry) {
    return { id: entry.id, revision: entry.revision };
  }

  async function save(entry) {
    const requestedName = nameInput.value;
    const reply = await request("save", {
      ...(entry && version(entry)), name: requestedName, body: body.value,
      tags: uniqueTags([...selectedTags, ...splitTags(tags.value)]).join("，"), pinned: pinned.checked,
    });
    if (reply.conflict) {
      if (nameInput.value !== requestedName) return;
      conflict = reply.conflict;
      conflictNote.hidden = false;
      update.hidden = Boolean(entry);
      conflictNote.textContent = entry ? "已有同名模板，请换一个名称。"
        : `「${conflict.name}」已存在。仅替换正文，保留原标签（${conflict.tags || "无"}）和置顶状态（${conflict.pinned ? "已置顶" : "未置顶"}）。`;
      return;
    }
    if (returnFocus) {
      clearSelection();
      search.value = requestedName;
      await openBrowse();
      search.select();
      feedback.textContent = "已保存。";
    } else {
      dialog.close();
      message("已保存到提示词库。");
    }
  }

  async function insertTemplate(entry, values) {
    const reply = await request("render", { ...version(entry), values });
    if (reply.missing.length) {
      feedback.textContent = `请填写 ${reply.missing.join("、")}。`;
      return;
    }
    draft.value = reply.text;
    reset();
    dialog.close();
    draft.focus();
    message(`已填入「${entry.name}」。`);
  }

  function selectFilter(next) {
    filter = next;
    for (const item of filters) item.setAttribute("aria-pressed", String(item.dataset.filter === next));
  }

  document.getElementById("open-library").addEventListener("click", () => {
    clearSelection();
    dialog.showModal();
    perform(openBrowse);
  });
  saveDraftButton.addEventListener("click", () => {
    openEdit(undefined, draft.value);
    dialog.showModal();
    nameInput.focus();
  });
  saveResultButton.addEventListener("click", () => {
    openEdit(undefined, result.value, resultContextCount);
    dialog.showModal();
    nameInput.focus();
  });
  close.addEventListener("click", () => { if (!busy) dialog.close(); });
  dialog.addEventListener("cancel", event => {
    if (busy || (returnFocus && edit.hidden)) event.preventDefault();
    if (!busy && returnFocus && edit.hidden) backToList();
  });
  compact.addEventListener("click", () => {
    const top = list.getBoundingClientRect().top;
    const anchor = [...list.children].find(row => row.getBoundingClientRect().bottom > top);
    const enabled = compact.getAttribute("aria-pressed") !== "true";
    compact.setAttribute("aria-pressed", String(enabled));
    list.classList.toggle("compact", enabled);
    anchor?.scrollIntoView({block:"start"});
  });
  clearFilters.addEventListener("click", resetFilters);
  create.addEventListener("click", () => { if (!busy) openEdit(); });
  dialog.addEventListener("close", () => { if (!dialog.open) tagRequest?.abort(); });
  for (const back of dialog.querySelectorAll("[data-library-back]")) {
    back.addEventListener("click", () => { if (!busy) backToList(); });
  }
  search.addEventListener("input", () => {
    if (!busy) feedback.textContent = "";
    renderList();
  });
  for (const item of filters) {
    item.addEventListener("click", () => {
      if (busy) return;
      selectFilter(item.dataset.filter);
      renderList();
    });
  }
  browse.addEventListener("keydown", event => {
    if (busy || event.isComposing || event.keyCode === 229 || !visibleItems.length) return;
    const cards = [...list.querySelectorAll(".template-link")];
    const index = cards.indexOf(event.target);
    if (event.target !== search && index < 0) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (event.key === "ArrowDown" && index === cards.length - 1 && cards.length < visibleItems.length)
        list.querySelector(".library-more button").click();
      else if (event.key === "ArrowDown") cards[Math.min(index + 1, cards.length - 1)].focus();
      else if (index === 0) search.focus();
      else cards[index < 0 ? cards.length - 1 : index - 1].focus();
    } else if (event.key === "Enter" && event.target === search) {
      event.preventDefault();
      selectTemplate(visibleItems[0]);
    }
  });
  tagFilter.addEventListener("change", renderList);
  ready.addEventListener("change", renderList);
  addTag.addEventListener("click", addTypedTags);
  tags.addEventListener("input", () => { addTag.disabled = splitTags(tags.value).length === 0; });
  tags.addEventListener("keydown", event => {
    if (event.key !== "Enter" || event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (!addTag.disabled && !busy) addTypedTags();
  });
  tagPicker.addEventListener("change", () => {
    const value = tagPicker.value;
    if (!value) return;
    selectedTags = uniqueTags([...selectedTags, value]);
    renderTagChips();
    if (tagPicker.disabled) tags.focus();
  });
  nameInput.addEventListener("input", () => {
    conflict = undefined;
    update.hidden = true;
    conflictNote.hidden = true;
    feedback.textContent = "";
  });
  edit.addEventListener("submit", event => {
    event.preventDefault();
    perform(() => save(selected));
  });
  update.addEventListener("click", () => {
    if (!conflict || !edit.reportValidity()) return;
    perform(async () => {
      await request("replaceBody", { ...version(conflict), body: body.value });
      dialog.close();
      message("已更新模板正文。");
    });
  });
  document.getElementById("delete-template").addEventListener("click", () => perform(async () => {
    await request("delete", version(selected));
    await openBrowse();
    feedback.textContent = "已删除模板。";
  }));
  variables.addEventListener("input", updatePreview);
  use.addEventListener("submit", event => {
    event.preventDefault();
    if (busy) return;
    const values = Object.fromEntries(new FormData(use));
    perform(() => insertTemplate(selected, values));
  });
}
