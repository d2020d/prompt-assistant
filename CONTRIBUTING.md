# Development and release checks

Keep examples synthetic. Exclude transcripts, credentials, local paths and personal templates from commits, screenshots and issue reports. Describe sensitive findings privately to the maintainers without posting working secrets.

## Code map

- `plugins/prompt-assistant/` contains the portable manifest, skill, standard-library MCP server and panel.
- `prompt_core.py` builds bounded model inputs. `codex_host.py` handles host-specific CLI operations. `library_store.py` owns SQLite schema v1.
- `scripts/install.py` lists the runtime files. Keep the public file allowlist in `scripts/check_release.py` current when adding files.
- Bump the version in `plugins/prompt-assistant/plugin.json`, update both guides and the changelog, and refresh the synthetic demo when changing the UI.

## Local tests

Run from the repository root. Python tests use temporary storage. The CLI integration check needs Codex CLI and unzip. It uses a temporary home and two ephemeral threads, without submitting a model turn. The extra-file refusal printed during this test is intentional.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tests/check_codex.py
```

For the optional panel test, install Node.js and Google Chrome. This test uses a synthetic MCP host and stubbed responses. No browser profile from your daily work is needed.

```sh
npm install --prefix build/browser --no-save --no-package-lock playwright@1.59.1
NODE_PATH="$PWD/build/browser/node_modules" node tests/panel.cjs
```

For desktop acceptance, open two throwaway conversations, check the version badge, and verify the correct conversation is selected only after opt-in. Confirm the draft survives cancellation, the suggested message respects the latest constraint, and pasting in the composer does not send it.

## Before distributing

Review and stage the intended public files. Build the archive, compare it with the index and verify the checksum. The local checker detects selected path and credential patterns. It cannot establish that every file is safe to publish. Review binary assets manually and scan both the checkout and extracted ZIP with a dedicated secrets scanner.

```sh
git diff --cached --check
python3 -B scripts/package-plugin.py
python3 -B scripts/check_release.py
(cd dist && shasum -a 256 -c *.sha256)
```

Never publish a ZIP of the entire working directory. The release installer needs the hidden marketplace manifest. Preserve it when extracting or moving the package.

## Release workflow

Pull requests run unit tests, the panel suite and an isolated installer check on macOS. Pushes to main and version tags also save the verified ZIP and checksum as a workflow artifact. No model credentials are required. Release publication remains manual.

Before tagging, update versioned download links, panel labels and both guides. Match the tag to the manifest, check the commit and test results, and publish only the versioned ZIP and its matching SHA-256 file. Download the two public assets together and verify the checksum again. Use [private reporting](SECURITY.md) for security concerns.
