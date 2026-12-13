# Changelog

## 0.9.1-beta · 2026-12-13

- Review the destination, masked draft and conversation excerpts before panel generation. Exclude individual messages and confirm a short-lived snapshot.
- Look up the current conversation first. Load library metadata in pages and fetch individual bodies on demand.
- Check endpoint and model fields for likely secrets. Reset connection settings separately from deleting a local Keychain entry.
- Limit environment variables inherited by Codex subprocesses. See [Privacy](PRIVACY.md) for limitations.

## 0.9.0-beta · 2026-12-13

- Version the conversation panel resource and check the cached entrypoint, version and model controls on install.
- Keep the Codex CLI default or select an OpenAI-compatible Chat Completions or Responses endpoint for panel generation.
- Store API keys in macOS Keychain, test the endpoint with a fixed input and display the active destination.
- Clear context selection on target changes and reject stale requests from other panels. Keep the draft on failure.

## 0.8.0-beta.2 · 2026-12-13

- Search across multiple fields, rank by relevance and highlight matching excerpts.
- Combine tag and variable filters with pins or recent items. Browse 50 results at a time and use the keyboard to pick a template.
- Create and pin templates from the picker. Return from previews without losing filters or scroll position.

## 0.8.0-beta · 2026-12-13

First standalone Codex beta prepared for review.

- Install into a stable user directory with one command. Check, update and remove the managed copy without deleting templates.
- Bundle the chat skill, MCP server, domain-aware rewriting, next-message suggestions and local template library.
- Require an explicit context flag for panel history operations, hide unnamed conversation previews and omit the raw thread ID from the open-panel result.
- Display the beta version in the panel. Include bilingual guides, a walkthrough and a local packaging check.

Known limitations include host-dependent panel rendering, a Chinese UI, variable model latency and manual pasting into the Codex composer. Desktop conversation switching still needs hands-on verification.

## 0.7.0 · Local preview

Used a directory registered directly as a local marketplace. The library schema remains compatible.
