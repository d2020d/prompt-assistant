# 数据流与隐私 · Privacy

[简体中文说明](README_zh.md) · [English guide](README.md)

## 中文

- **安装**只调用本机 Codex CLI 管理插件并测试 MCP 握手。插件通过标准输入输出通信，无需常驻 HTTP 端口。插件代码未加入统计服务。Codex 自身的网络连接、日志和数据保留由宿主及账号设置决定。
- **聊天技能**在已有的 Codex 对话里工作。面板的会话开关只控制面板是否额外读取会话历史，不能隔离聊天模型已经看到的内容。
- **面板生成**会把草稿、改写规则和按需选取的片段交给本机已登录的 Codex CLI，使用默认模型，会消耗额度。CLI 以临时只读模式在单独的临时目录中运行，正文走标准输入。临时模式不能保证模型服务或宿主完全不留日志。取消不能撤回已提交的数据。
- **参考会话**默认关闭。宿主可能在工具调用的元数据中附带会话 ID。启用后向本机请求最近 50 个会话的列表，必要时单独核对当前会话。面板只显示标题或未命名标识。点击生成时读取所选会话最近 5 轮。改写只取最近 5 条用户消息，每条最多 300 字符，合计最多 1200 字符。下一句建议包含用户和助手最终答复，最多 12 个片段、6000 字符。无关工具输出不作为历史发送。
- **模板**仅在保存时持久化到本机 SQLite，内容未加密。使用面板会把模板内容交给宿主界面。聊天搜索会返回名称、标签、变量名等，套用时相应正文会进入对话。工具调用参数和结果可能出现在宿主记录中。不要保存密码、令牌或他人隐私。复制会写入剪贴板。
- **删除和备份**可在提示词库中删除单条模板。卸载保留数据库。完整备份或删除前先退出相关客户端。macOS 旧版与插件共用数据库，任一入口的改动都会影响另一端。删除本地模板不会移除历史对话中的副本。

## English

- **Installation** calls the local Codex CLI and verifies MCP startup. Communication uses stdio. The plugin has no HTTP listener or added analytics. Codex controls its own network access, logs and retention.
- **Chat** uses the current conversation. The panel switch cannot hide context already available to the chat model.
- **Panel generation** passes the draft, instructions and selected excerpts to a signed-in Codex CLI using the default model. It uses a temporary directory, read-only sandbox, ephemeral run and stdin for text. Model usage counts toward your quota. These settings do not guarantee zero retention by Codex or the provider. Cancellation cannot retract data already sent.
- **Conversation context** defaults to off. Host metadata may include a thread ID. Enabling context requests up to 50 recent local threads and may look up the active thread separately. Only titles or unnamed labels are shown. Generation reads the latest five turns of the selected thread. Rewriting uses up to five user excerpts of at most 300 characters each, 1200 total. Suggestions use up to 12 user and final assistant excerpts, 6000 characters total. Tool outputs are excluded.
- **Templates** are stored in local plaintext SQLite when saved. Panel tools expose templates to the UI host. Chat search returns metadata including names, tags and variable names. Rendering a template returns its text to the conversation. Hosts can retain tool inputs and results. Keep secrets out of drafts and templates. Copying writes to the clipboard.
- **Removal** keeps the library. Delete individual entries in the panel. Close clients before backing up or deleting the database. The macOS library is shared with the legacy web panel. Changes affect both. Removing templates cannot erase existing chat copies.

## 本机存储位置 · Local paths

| 内容 / Item | 路径 / Path |
| --- | --- |
| macOS templates | `~/Library/Application Support/Codex Prompt Enhancer/prompt-library.sqlite3` |
| Other systems (untested) | `~/.local/share/prompt-assistant/prompt-library.sqlite3` |
| Installer-managed files | `${CODEX_HOME:-$HOME/.codex}/prompt-assistant/marketplace/` |
| Codex plugin cache | `${CODEX_HOME:-$HOME/.codex}/plugins/cache/prompt-workbench/` |

Only install trusted plugins and use trusted MCP hosts. Panel visibility hints are not an authorization boundary. Review the selected conversation before generation. Never include private transcripts, credentials or databases in a public issue.
