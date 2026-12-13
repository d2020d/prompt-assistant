# 增强 Prompt · Prompt Assistant

[下载 v0.9.1-beta](https://github.com/d2020d/prompt-assistant/releases/download/v0.9.1-beta/prompt-assistant-0.9.1-beta.zip) · [预发布说明](https://github.com/d2020d/prompt-assistant/releases/tag/v0.9.1-beta) · [English](README.md) · [隐私](PRIVACY.md) · [版本记录](CHANGELOG.md)

在 Codex 右侧把草稿改写成清晰的任务指令。也可以从本机提示词库选用模板，或开启会话参考，让模型建议下一句。**每次先预览，发不发送由你决定。**

| 改写草稿，保留原意和约束 | 搜索模板，填入变量 |
| :---: | :---: |
| ![草稿和改写预览](docs/rewrite.png) | ![提示词库与标签筛选](docs/library.png) |

以上为测试宿主中的插件界面，使用虚构示例和固定回复。已通过 Codex App Server 验证新版面板入口和资源。不同对话间的自动预选与主输入框粘贴仍在验收，请在生成前核对所选会话。

## 快速安装

需要 macOS、已登录且支持 `codex plugin add` 的 Codex CLI（已测 0.156.1 和 0.177.1）、带 SQLite 的 Python 3.9+。插件自带 MCP 服务。支持 MCP Apps 的客户端可使用中文侧栏，也可以直接在对话中使用技能。

**交给 Codex 安装**。复制下面整段发给 Codex，无需预先下载。

```text
请从 https://github.com/d2020d/prompt-assistant/releases/tag/v0.9.1-beta 下载 prompt-assistant-0.9.1-beta.zip 和同名 .sha256 文件到临时目录。用 shasum -a 256 -c 验证校验文件，失败就停止。解压后进入含 install.sh 的目录，检查安装脚本和 scripts/install.py。如果 prompt-workbench 已被其他来源占用，请停止并告诉我。确认无异常后运行 sh install.sh 和 sh install.sh --check，告诉我检查结果。无需调用模型测试。
```

**自行安装**。下载 [ZIP](https://github.com/d2020d/prompt-assistant/releases/download/v0.9.1-beta/prompt-assistant-0.9.1-beta.zip) 和 [校验文件](https://github.com/d2020d/prompt-assistant/releases/download/v0.9.1-beta/prompt-assistant-0.9.1-beta.zip.sha256)，放在同一个空目录。在该目录打开终端执行以下命令。已克隆仓库的用户在仓库根目录运行最后一行即可。

```sh
shasum -a 256 -c prompt-assistant-0.9.1-beta.zip.sha256 &&
unzip -q prompt-assistant-0.9.1-beta.zip &&
cd prompt-assistant &&
sh install.sh
```

**打开面板**。看到「右侧入口及模型设置资源通过检查」后，在 Codex **新建对话 → 右侧「＋」→「增强 Prompt · 0.9.1-beta」**。旧对话可能继续使用升级前的进程。安装器将运行文件复制到 Codex 用户目录、注册本地来源 `prompt-workbench` 并验证 MCP 握手。成功后可删除下载目录。安装不会提交模型请求。

## 第一次使用

输入 `$prompt-assistant`，选择增强 Prompt 提供的技能。有些客户端显示完整名称 `prompt-assistant:prompt-assistant`。

| 你想做什么 | 可以直接输入 |
| --- | --- |
| 改写草稿 | `$prompt-assistant 帮我改写：看近 7 天的日志，按天做表，不改原文件。` |
| 继续当前任务 | `$prompt-assistant 根据这段对话建议下一句，只给一条。` |
| 收藏模板 | `$prompt-assistant 保存模板「日志检查」，正文是：按天汇总最近 {{天数}} 天的日志。` |
| 使用模板 | `$prompt-assistant 用「日志检查」模板，天数填 7。` |
| 打开面板 | `$prompt-assistant 打开增强 Prompt 面板` |

例如，输入「看下 /tmp/codex-uat 近 7 天日志，按天做个表，别改原文件。」可以得到以下改写。

> 查看 /tmp/codex-uat 中近 7 天的日志，按天汇总成表格。仅进行只读检查，不修改原文件。

## 面板怎么用

![在 340 像素宽的测试面板中改写草稿并填入带变量的模板](docs/demo.gif)

演示使用真实界面、合成数据和固定回复，播放速度不代表模型响应时间。

1. 在支持的客户端打开对话右侧的「增强 Prompt · 0.9.1-beta」。顶部标有 `Codex · 0.9.1-beta`。输入 2–4000 个字符，点击「增强」。默认自动判断领域，也可以手动指定。
2. 「参考当前会话」默认关闭。开启后核对选中的会话，识别不到时按标题选择。点击「建议下一句」会参考最近的用户消息与助手回复，可以留空草稿。
3. 在「发送前确认」中核对服务地址或模型、草稿和会话片段。可以修改本次草稿并取消勾选无关片段。「建议下一句」只用会话，至少保留一条用户消息。检查自动遮蔽有没有遗漏，再点「确认发送」。点「返回」会保留原稿，无需调用模型。
4. 核对生成结果，再复制到 Codex 主输入框。「替换面板草稿」只改面板中的文本。可保存草稿或结果，在提示词库中按名称、标签、正文搜索，或用置顶和最近使用快速查找。
5. 模板中用 `{{变量名}}` 标记每次变化的内容。选择模板、填入变量后再预览。保存前检查个人信息、路径及会话细节。

### 切换面板模型

在面板右上角点「跟随 Codex」或当前模型名。初次使用默认为本机已登录的 Codex CLI，CLI 自行选择默认模型，可能与左侧对话不同。该设置只影响面板的「增强」和「建议下一句」。聊天技能继续使用当前对话模型，独立的 MCP 生成工具继续使用 CLI。

1. 选择「自定义 OpenAI 兼容 API」，输入受信任的 Base URL，例如 `https://api.example.com/v1`。仅本机回环地址允许 HTTP。地址中不要放密钥、查询参数或具体接口名。
2. 点「录入或更新 API Key」。在 macOS 弹窗中核对地址，输入该服务的密钥。确认后会立即写入钥匙串，同地址的旧值会被替换。不要把密钥发到聊天或填入模型 ID。已为此地址录入过密钥可跳过。
3. 选择 Chat Completions 或 Responses，填写服务支持的模型 ID。插件会自动追加 `/chat/completions` 或 `/responses`。服务需支持 Bearer 认证及非流式 JSON。
4. 点「测试连接」发送固定短句，可能产生少量费用。测试不发送草稿、会话或模板，也不切换生成方式。点「保存设置」后才启用。
5. 切换目标会关闭会话参考并清除上一次预览，保留原草稿。自定义接口失败时不会转发到其他模型。其他已打开面板如提示设置变更，请重新打开模型设置核对。切回「跟随 Codex」时保留上一组自定义参数。

先在自定义 API 中核对地址，点「删除此地址密钥」并在系统窗口确认，即可删除本机对应的钥匙串条目。若删除的是当前使用的密钥，面板会切回跟随 Codex。「清除自定义设置」仅移除保存的地址、协议和模型，并恢复跟随 Codex。

### 快速选用提示词

列表默认显示字数，搜索命中正文时会显示部分摘要。选用或编辑时才加载单条正文。点击「紧凑」收起标签，方便快速浏览长列表。

输入 `开发 超时` 可找到带「开发」标签且正文包含「超时」的提示词。每个词都要命中名称、标签或正文，名称完全匹配的排在最前。点击标签或从下拉框选择标签，可叠加「置顶」「最近使用」中的一项。只想看无需填变量的模板，勾选「免填变量」。点击「重置」恢复全部。

在搜索框按回车选用第一条，也可用 ↑ ↓ 选择后按回车。空草稿会直接填入无变量的提示词。已有草稿时先预览，确认后才替换。按 Esc 从预览返回，保留筛选条件和浏览位置。

## 检查、更新和卸载

使用下列命令无需保留下载目录。更新时，从新版本目录重新执行 `sh install.sh`。

```sh
sh "${CODEX_HOME:-$HOME/.codex}/prompt-assistant/marketplace/install.sh" --check
```

卸载使用下面的命令。它会移除本安装器管理的插件和来源，保留本机模板库。

```sh
sh "${CODEX_HOME:-$HOME/.codex}/prompt-assistant/marketplace/install.sh" --uninstall
```

### 从 0.7.0 升级

旧版直接注册了解压目录。若出现同名来源提示，先用 `codex plugin marketplace list --json` 核实 `prompt-workbench` 属于自己安装的旧版，且没有其他插件依赖此来源。仅在确认后从新版目录运行以下命令。保留旧目录以便回退。

```sh
codex plugin remove prompt-assistant@prompt-workbench
codex plugin marketplace remove prompt-workbench
sh install.sh
```

## 常见问题

- **升级后仍是旧版？** 已打开的对话可能保留旧的插件服务。请在新对话右侧「＋」选择「增强 Prompt · 0.9.1-beta」，核对顶部版本和右上角模型按钮。浏览器中指向本机 8320 端口的页面是独立旧网页，刷新它不会切换到插件。
- **找不到入口或版本不对？** 运行上方检查命令。它会比对插件缓存与已安装的源码，验证入口、版本和模型设置资源，无法判断桌面窗口是否实际显示。若缓存不一致，从新版解压目录重跑安装。检查通过仍没有入口时，先保存草稿，等待进行中的工作完成，再退出并重开 Codex。客户端未提供面板时，可使用聊天技能。
- **生成失败或等待较久？** 默认模式请检查 `codex login status`。CLI 忽略用户配置文件，单次生成超时为 45 秒。自定义模式请核对地址、接口类型、模型 ID 和密钥，连接及读取的超时为 45 秒。取消会丢弃结果，已经发出的请求可能继续消耗额度。
- **信息发往哪里？** 草稿和所选会话片段会交给面板当前显示的生成服务。模板以明文保存在本机，macOS 与旧版网页共用。聊天里的技能运行在现有对话内。详见[数据流与隐私](PRIVACY.md)。

[MIT 许可证](LICENSE) · 目前没有承诺 Windows、Linux 或其他智能体的兼容性。

[私下报告安全问题](SECURITY.md)
