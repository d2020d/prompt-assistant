# Prompt Assistant for Codex

English · [简体中文](README_zh.md) · [Privacy](PRIVACY.md) · [Changelog](CHANGELOG.md)

Turn rough notes into a prompt, suggest the next message from a conversation, or reuse a local template. Review the result before sending it.

**v0.9.0-beta** targets Codex on macOS. The skill works in chat. The optional Chinese-language panel depends on the host's MCP Apps support. Windows, Linux and other agents have not been validated.

## Install

Use a signed-in Codex CLI with `codex plugin add` (tested on 0.156.1) and Python 3.9+ with SQLite. The plugin includes its own stdio MCP server and uses the Python standard library.

If you downloaded the ZIP and its companion checksum, run `shasum -a 256 -c prompt-assistant-0.9.0-beta.zip.sha256` in the download directory before extracting.

Extract the release ZIP or clone the repository. Open the directory containing `install.sh` in Codex and send this message.

> Inspect install.sh and scripts/install.py, install Prompt Assistant and run sh install.sh --check. Stop if the marketplace name is already in use by another source.

Alternatively, run this command from that directory.

```sh
sh install.sh
```

The installer copies the runtime to your Codex home, adds a local marketplace, enables the plugin and tests the MCP handshake without calling a model. Once it succeeds, you can delete the download. Start a new Codex chat and choose **增强 Prompt · 0.9.0-beta** from the right-hand **+** menu.

## Try it

Select `$prompt-assistant` in chat. The fully qualified name can appear as `prompt-assistant:prompt-assistant`.

| Goal | Example message |
| --- | --- |
| Rewrite | `$prompt-assistant Rewrite this draft: check 7 days of logs, table by day, leave files intact.` |
| Suggest a follow-up | `$prompt-assistant Suggest one next message based on this conversation.` |
| Save a template | `$prompt-assistant Save a template named Log report with the body: Summarize the last {{days}} days of logs by day.` |
| Fill variables | `$prompt-assistant Use Log report with days set to 7.` |
| Open the panel | `$prompt-assistant Open the Prompt Assistant panel.` |

A draft like “check 7 days of logs, table by day, leave files intact” can produce the following rewrite.

> Review the last 7 days of logs and summarize them in a table with one row per day. Do not modify the original files.

## Panel walkthrough

![Rewrite a draft and fill a template in the 340px test panel](docs/demo.gif)

This recording uses synthetic inputs and fixed responses. Playback speed does not reflect model latency.

1. Look for **增强 Prompt · 0.9.0-beta** in the conversation panel. The beta displays `Codex · 0.9.0-beta`. Enter 2–4000 characters and click **增强** (rewrite). The default automatically selects a domain.
2. **参考当前会话** (use conversation) is off by default. Enable it to check the selected conversation or pick one manually. **建议下一句** suggests a follow-up even with an empty draft.
3. Review the result, then copy and paste it into Codex. Replacing the panel draft only updates the panel. Nothing is sent to the conversation automatically.
4. Save a draft or result to **提示词库** (library). Search by name, tag or body, pin favorites, or fill in `{{variable}}` placeholders.

### Choose the panel model

Click **跟随 Codex** or the model ID at the top right. A fresh install uses the signed-in CLI default, which can differ from the active chat model. The setting affects panel rewrites and suggestions. The chat skill uses the conversation model. Standalone MCP generation tools keep using the CLI.

1. Choose **自定义 OpenAI 兼容 API**. Enter a trusted base URL such as `https://api.example.com/v1`. HTTP is accepted only on loopback. Omit credentials, query parameters and endpoint suffixes.
2. Click **录入或更新 API Key**, verify the address in the macOS dialog and enter your key there. Confirming immediately replaces the Keychain entry for that base URL. Skip this step if the key is already stored. Never paste a key into chat.
3. Choose Chat Completions or Responses and supply the model ID. The plugin appends `/chat/completions` or `/responses`. The endpoint must support Bearer authentication and non-streaming JSON.
4. **测试连接** sends a fixed short request without your draft or history. It may cost tokens. Click **保存设置** to activate the provider.
5. Changes clear the preview and disable conversation context while preserving the draft. A failed request never switches providers. Other open panels must recheck changed settings. Switching back to Codex keeps the custom profile available.

### Find and use a template

Select **紧凑** for a compact list with one-line excerpts. Toggle it again to reveal tag buttons and longer excerpts.

Type words separated by spaces, for example `API timeout`. Every word must appear somewhere in the name, tags or body. Exact names come first. Click a tag or choose one from the dropdown, then combine it with pinned or recent items. Check **免填变量** for templates with no placeholders. **重置** clears all filters.

Press Enter to pick the first result or use ↑ and ↓ to choose another. A template with no variables fills an empty draft immediately. If a draft exists, confirm the replacement in the preview. Esc returns from preview without losing your place.

### After an upgrade

An existing conversation can keep its original plugin process. Open a new conversation, choose **增强 Prompt · 0.9.0-beta** from the right-hand **+** menu and check the version and model button. The old browser page on port 8320 runs independently. Refreshing that page does not upgrade it.

The check below compares the installed files with the plugin cache and verifies the conversation entrypoint, versioned UI and model settings. It cannot confirm visual rendering. If the cache differs, reinstall from the new package. If the menu is missing after a successful check, save drafts and finish running work before restarting Codex.

## Check, update or remove

Re-run `sh install.sh` from a newer release to update a managed install. The installed copy supports these commands after the download is gone.

```sh
sh "${CODEX_HOME:-$HOME/.codex}/prompt-assistant/marketplace/install.sh" --check
```

To remove the managed plugin and its marketplace while keeping your local library, run the following command.

```sh
sh "${CODEX_HOME:-$HOME/.codex}/prompt-assistant/marketplace/install.sh" --uninstall
```

### Moving from 0.7.0

The previous installer registered the download directory directly. If the installer reports an existing source, inspect `codex plugin marketplace list --json`. Only proceed if `prompt-workbench` is your old installation and no other plugin relies on it. Keep the old directory for rollback and run the following from the new release.

```sh
codex plugin remove prompt-assistant@prompt-workbench
codex plugin marketplace remove prompt-workbench
sh install.sh
```

## Troubleshooting

- **Missing skill or panel?** Open a new chat or restart Codex. Run the check above. A successful handshake verifies the runtime. The host decides whether to render the panel. Use the chat skill if the UI is unavailable.
- **Slow or failed generation?** In the default mode check `codex login status`. The CLI ignores user configuration and has a 45-second generation timeout. For a custom API check the URL, protocol, model ID and key. Connection and read timeouts are 45 seconds. Cancellation discards the result but a submitted request may still consume quota.
- **What leaves the device?** The model receives drafts and any selected conversation excerpts. The chat skill runs inside the existing conversation. Templates are stored locally in plaintext. Read [Privacy](PRIVACY.md) before using sensitive material.

[MIT license](LICENSE)
