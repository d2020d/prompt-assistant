# Prompt Assistant · 增强 Prompt

[English](README.md) · 简体中文 · [隐私说明](PRIVACY.md) · [版本记录](CHANGELOG.md)

在 Codex 里把随手写的需求整理成可发送的提示词。可以让助手建议下一句，或从本机提示词库中套用常用模板。**先预览，由你决定是否发送。**

**v0.8.0-beta.2** 首批面向 macOS 上使用 Codex 的用户。面板界面为中文。可直接在聊天中使用技能。右侧面板取决于客户端对 MCP Apps 的支持。

## 安装

需要已登录的 Codex CLI（已测 0.156.1，须支持 `codex plugin add`）、Python 3.9+ 和标准库 SQLite。无需单独安装 MCP 服务器、Apple 应用或 Python 依赖。

如果同时下载了安装包和校验文件，解压前可在下载目录执行 `shasum -a 256 -c prompt-assistant-0.8.0-beta.2.zip.sha256` 核对文件完整性。

下载试用版 ZIP 并解压，或克隆仓库。在 Codex 打开含有 `install.sh` 的目录，发送这句话即可。

> 请检查这个目录的 install.sh 和 scripts/install.py，安装 Prompt Assistant，并运行 sh install.sh --check 确认插件能加载。若已有同名来源，请先告诉我。

也可以直接在这个目录的终端运行一条命令。

```sh
sh install.sh
```

看到「已启用」后新建 Codex 对话。安装器将必要文件复制到 Codex 的用户目录，注册本地来源 `prompt-workbench`，验证插件和 MCP 握手。成功后可以删除解压目录。安装过程不会提交模型请求。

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

1. 在支持的客户端打开对话右侧的「增强 Prompt」。顶部标有 `Codex · 0.8.0-beta.2`。输入 2–4000 个字符，点击「增强」。默认自动判断领域，也可以手动指定。
2. 「参考当前会话」默认关闭。开启后核对选中的会话，识别不到时按标题选择。点击「建议下一句」会参考最近的用户消息与助手回复，可以留空草稿。
3. 核对预览，再复制到 Codex 主输入框。「替换面板草稿」只改面板中的文本。可保存草稿或结果，在提示词库中按名称、标签、正文搜索，或用置顶和最近使用快速查找。
4. 模板中用 `{{变量名}}` 标记每次变化的内容。选择模板、填入变量后再预览。保存前检查个人信息、路径及会话细节。

### 快速选用提示词

点击「紧凑」收起标签并缩短摘要，方便快速浏览长列表。再点一次恢复详细视图。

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

- **找不到技能或面板？** 新建对话，必要时完全退出并重开 Codex。用上方检查命令核对版本。握手成功只表示工具可加载。若宿主没有展示面板，先用聊天技能。旧版网页不属于此安装包。
- **生成失败或等待较久？** 检查 `codex login status`。面板调用 CLI 默认模型，忽略用户配置文件，依赖自定义供应商的环境可能不可用。单次生成超时为 45 秒。取消会丢弃结果，已经发出的请求可能继续消耗额度。
- **信息发往哪里？** 面板草稿和选中的会话片段会交给 Codex 模型。模板以明文保存在本机，macOS 与旧版网页共用。聊天里的技能运行在现有对话内。详见[数据流与隐私](PRIVACY.md)。

[MIT 许可证](LICENSE) · 目前没有承诺 Windows、Linux 或其他智能体的兼容性。
