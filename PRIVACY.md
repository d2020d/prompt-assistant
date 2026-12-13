# 数据流与隐私 · Privacy

[简体中文说明](README_zh.md) · [English guide](README.md)

## 中文

- **安装**只调用本机 Codex CLI 管理插件并测试 MCP 握手。插件通过标准输入输出通信，无需常驻 HTTP 端口。插件代码未加入统计服务。Codex 自身的网络连接、日志和数据保留由宿主及账号设置决定。
- **聊天技能**在已有的 Codex 对话里工作。面板的会话开关只控制面板是否额外读取会话历史，不能隔离聊天模型已经看到的内容。
- **默认模式**会把草稿、改写规则和按需选取的片段交给本机已登录的 Codex CLI，使用默认模型，会消耗额度。CLI 以临时只读模式在单独的临时目录中运行，正文走标准输入。临时模式不能保证模型服务或宿主完全不留日志。取消不能撤回已提交的数据。
- **自定义 API** 会将同样的规则和素材发往指定服务，按其计费与留存政策处理。测试连接仅发送固定短句。地址、模型 ID 和协议会经过 MCP 宿主，并保存在本机用户目录。不要在这些字段中填入密钥。API Key 通过 macOS 隐藏输入窗口录入，由插件进程使用系统钥匙串读写，按规范化的完整 Base URL 区分，不经过 MCP。请求不跟随重定向。更换目标后需要重新开启会话参考。
- **发送前确认**会在面板内尝试遮蔽草稿中的密钥、令牌、邮箱和本机用户目录。插件也会检查模型输入、会话标题和会话片段，并拦截疑似夹带凭据的地址或模型 ID。规则可能误判或遗漏。模型只收到确认后的素材与规则，宿主仍可接触工具参数和预览。聊天技能和独立 MCP 调用没有面板确认步骤。
- **代理和环境**。本机代理仍可转发到远端。请核对其上游、日志、备份和访问权限，使用独立密钥。安装插件不会更改代理配置。启动 Codex CLI 时仅转交必要的路径、用户、语言、证书和代理等环境变量。CLI 仍可访问其登录状态。
- **清除设置**会移除 model.json 并恢复跟随 Codex。要删除本机密钥，先在自定义模式中核对地址，点「删除此地址密钥」并在系统弹窗确认。也可在「钥匙串访问」中搜索 `Prompt Assistant API` 后按地址删除。服务端密钥仍需到提供方撤销。切回 Codex 和卸载都会保留配置与密钥。
- **参考会话**默认关闭。宿主可能在工具调用的元数据中附带会话 ID。启用后优先查询当前会话，仅在无法识别或点「切换会话」后请求最多 50 个最近会话。面板只显示标题或未命名标识。准备预览时读取所选会话最近 5 轮。改写只取最近 5 条用户消息，每条最多 300 字符，合计最多 1200 字符。下一句建议包含用户和助手最终答复，最多 12 个片段、6000 字符。工具输出不作为历史发送。遮蔽后的片段在插件内存中最多保留 120 秒，最多 8 组。确认时仅使用此次预览勾选的片段，不再读取新增消息。超时请重新预览。
- **模板**仅在保存时持久化到本机 SQLite，内容未加密。面板按需请求标签和分页列表，名称、标签、字数与搜索摘要可能出现在宿主记录中。选用、编辑或保存时会传输单条原始正文，保存时不会自动遮蔽。聊天搜索会返回名称、标签、变量名等，套用时相应正文会进入对话。工具调用参数和结果可能出现在宿主记录中。不要保存密码、令牌或他人隐私。复制会写入剪贴板。清除面板只清除当前草稿和结果，无法清除剪贴板历史或撤回已发出的请求。
- **删除和备份**可在提示词库中删除单条模板。卸载保留数据库。完整备份或删除前先退出相关客户端。macOS 旧版与插件共用数据库，任一入口的改动都会影响另一端。删除本地模板不会移除历史对话中的副本。

## English

- **Installation** calls the local Codex CLI and verifies MCP startup. Communication uses stdio. The plugin has no HTTP listener or added analytics. Codex controls its own network access, logs and retention.
- **Chat** uses the current conversation. The panel switch cannot hide context already available to the chat model.
- **Default panel generation** passes the draft, instructions and selected excerpts to a signed-in Codex CLI using the default model. It uses a temporary directory, read-only sandbox, ephemeral run and stdin for text. Model usage counts toward your quota. These settings do not guarantee zero retention by Codex or the provider. Cancellation cannot retract data already sent.
- **Custom API** sends the same rules and inputs to the selected provider. Its pricing and retention apply. The connection test sends a fixed short message. The host handles the base URL, protocol and model ID, which are saved locally. Keep keys out of these fields. A masked macOS dialog accepts the key. The plugin process stores and retrieves it in Keychain by normalized base URL. The key does not pass through MCP. Redirects are disabled and a target change turns off conversation context.
- **Before sending**, the panel tries to mask keys, tokens, email addresses and user home paths in the draft. The plugin checks model inputs, conversation titles and excerpts, and rejects some credential-like URLs and model IDs. Detection can miss secrets or mask ordinary text. The host can see tool inputs and previews. The panel confirmation step does not cover chat skills or standalone MCP calls.
- **Proxies and environment**. Local proxies can forward requests to external services. Review upstreams, logs, backups and access controls. Use a dedicated key. Installation leaves proxy settings alone. Child Codex processes receive an allowlist of path, user, locale, certificate and proxy variables and can access their login state.
- **Reset** removes model.json and returns to Codex. To remove a local key, verify the URL in custom settings and confirm **删除此地址密钥** in the system dialog. You can also find `Prompt Assistant API` in Keychain Access by URL. Revoke the key separately with the provider. Switching back to Codex and uninstalling both preserve settings and keys.
- **Conversation context** defaults to off. Host metadata may include a thread ID. Enabling context tries the current conversation first. The panel requests up to 50 recent threads only if identification fails or you choose to switch conversations. Only titles or unnamed labels are shown. Preview reads the latest five turns of the selected thread. Rewriting uses up to five user excerpts of at most 300 characters each, 1200 total. Suggestions use up to 12 user and final assistant excerpts, 6000 characters total. Tool outputs are excluded. The plugin keeps up to eight masked previews in memory for up to 120 seconds. Confirmation uses only checked excerpts from that preview. New messages require a new preview.
- **Templates** are stored in local plaintext SQLite when saved. The host sees tags, paginated metadata and partial search matches. Selecting, editing or saving a template passes the individual raw body through the host. Saving preserves unmasked text. Chat search returns metadata including names, tags and variable names. Rendering a template returns its text to the conversation. Hosts can retain tool inputs and results. Keep secrets out of drafts and templates. Copying writes to the clipboard. Clearing the panel clears the draft and result only. It cannot erase clipboard history or recall submitted requests.
- **Removal** keeps the library. Delete individual entries in the panel. Close clients before backing up or deleting the database. The macOS library is shared with the legacy web panel. Changes affect both. Removing templates cannot erase existing chat copies.

## 本机存储位置 · Local paths

| 内容 / Item | 路径 / Path |
| --- | --- |
| macOS model settings | `~/Library/Application Support/Prompt Assistant/model.json` |
| macOS templates | `~/Library/Application Support/Codex Prompt Enhancer/prompt-library.sqlite3` |
| Other systems (untested) | `~/.local/share/prompt-assistant/prompt-library.sqlite3` |
| Installer-managed files | `${CODEX_HOME:-$HOME/.codex}/prompt-assistant/marketplace/` |
| Codex plugin cache | `${CODEX_HOME:-$HOME/.codex}/plugins/cache/prompt-workbench/` |

Only install trusted plugins and use trusted MCP hosts. Panel visibility hints are not an authorization boundary. Review the selected conversation before generation. Never include private transcripts, credentials or databases in a public issue.
