{
  const dialog = document.getElementById("library");
  const browse = document.getElementById("library-browse");
  const search = document.getElementById("library-search");
  const filters = [...document.querySelectorAll("#library-filters button")];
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

  function renderList() {
    const query = normalize(search.value);
    list.replaceChildren();
    visibleItems = items.filter(({ entry }) => {
      if (filter === "pinned" && !entry.pinned) return false;
      if (filter === "recent" && !entry.lastUsed) return false;
      return [entry.name, entry.tags, entry.body].some(value => normalize(value).includes(query));
    });
    if (filter === "recent") visibleItems.sort((a, b) => b.entry.lastUsed - a.entry.lastUsed);
    for (const item of visibleItems) {
      const { entry } = item;
      const row = document.createElement("li");
      row.className = "template-row";
      const label = button("", () => selectTemplate(item), "template-link");
      label.setAttribute("aria-label", entry.name);
      label.title = entry.name;
      const title = document.createElement("strong");
      title.textContent = entry.name;
      label.append(title);
      const excerpt = document.createElement("span");
      excerpt.className = "template-excerpt";
      excerpt.textContent = entry.body.replace(/\s+/gu, " ").trim();
      label.append(excerpt);
      row.append(label);
      if (entry.pinned || entry.tags) {
        const metadata = document.createElement("span");
        metadata.className = "template-tags";
        metadata.textContent = [entry.pinned ? "已置顶" : "", entry.tags].filter(Boolean).join(" · ");
        label.append(metadata);
      }
      const actions = document.createElement("details");
      actions.className = "template-menu";
      const menu = document.createElement("summary");
      menu.textContent = "更多";
      menu.setAttribute("aria-label", `更多操作 ${entry.name}`);
      const details = button("查看详情", () => openUse(item));
      const change = button("编辑", () => openEdit(entry));
      change.setAttribute("aria-label", `编辑 ${entry.name}`);
      const erase = button("删除", () => openDelete(entry));
      erase.setAttribute("aria-label", `删除 ${entry.name}`);
      actions.append(menu, details, change, erase);
      row.append(actions);
      list.append(row);
    }
    if (!visibleItems.length) {
      const empty = document.createElement("li");
      if (query) empty.textContent = "没有匹配的提示词。";
      else if (filter === "pinned") empty.textContent = "还没有置顶模板。";
      else if (filter === "recent") empty.textContent = "还没有最近填入草稿的模板。";
      else empty.textContent = "还没有模板。可以先保存一条草稿或改写结果。";
      list.append(empty);
    }
  }

  async function openBrowse() {
    show(browse);
    list.replaceChildren();
    items = [];
    visibleItems = [];
    feedback.textContent = "正在读取提示词…";
    search.focus();
    items = await request("list");
    renderList();
    feedback.textContent = "";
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
    dialog.close();
    message("已保存到提示词库。");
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
    search.value = "";
    selectFilter("all");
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
  dialog.addEventListener("cancel", event => { if (busy) event.preventDefault(); });
  dialog.addEventListener("close", () => { if (!dialog.open) tagRequest?.abort(); });
  for (const back of dialog.querySelectorAll("[data-library-back]")) {
    back.addEventListener("click", () => perform(openBrowse));
  }
  search.addEventListener("input", renderList);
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
      if (event.key === "ArrowDown") cards[Math.min(index + 1, cards.length - 1)].focus();
      else if (index === 0) search.focus();
      else cards[index < 0 ? cards.length - 1 : index - 1].focus();
    } else if (event.key === "Enter" && event.target === search) {
      event.preventDefault();
      const exact = visibleItems.find(({ entry }) => normalize(entry.name) === normalize(search.value));
      if (exact || visibleItems.length === 1) selectTemplate(exact ?? visibleItems[0]);
      else cards[0].focus();
    }
  });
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
