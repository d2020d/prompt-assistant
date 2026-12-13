"""Install an allowlisted local marketplace. Never copy the user's whole checkout."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = Path("plugins/prompt-assistant")
MARKET = "prompt-workbench"
IDENTITY = f"{PLUGIN.name}@{MARKET}"
CATALOG = Path(".agents/plugins/marketplace.json")
RUNTIME = [CATALOG, Path("install.sh"), Path("scripts/install.py")] + [
    PLUGIN / name
    for name in (
        "start",
        "plugin.json",
        "mcp.json",
        "server.py",
        "library_store.py",
        "prompt_core.py",
        "codex_host.py",
        "providers.py",
        "privacy.py",
        "credentials.py",
        "skills/prompt-assistant/SKILL.md",
        "web/index.html",
        "web/library.js",
        "web/bridge.js",
        "web/panel.js",
        "web/panel.css",
    )
]
VERSION = json.loads((ROOT / PLUGIN / "plugin.json").read_text(encoding="utf8"))["version"]


def run(*args):
    # Resolve marketplaces outside the checkout, so repo discovery cannot fake a successful install.
    with tempfile.TemporaryDirectory() as work:
        proc = subprocess.run(
            ["codex", *args], cwd=work, capture_output=True, text=True, timeout=90, check=False
        )
    if proc.returncode:
        raise RuntimeError(
            f"codex {' '.join(args[:3])} failed. Check codex --version and plugin settings."
        )
    return proc.stdout


def sources():
    return json.loads(run("plugin", "marketplace", "list", "--json"))["marketplaces"]


def installed():
    return next(
        (
            p
            for p in json.loads(run("plugin", "list", "--marketplace", MARKET, "--json"))["installed"]
            if p.get("pluginId") == IDENTITY and p.get("installed")
        ),
        None,
    )


def smoke(folder):
    uri = f"ui://prompt-assistant/{VERSION}/panel.html"
    stream = [
        {
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "clientInfo": {"name": "install-check", "version": VERSION},
                "capabilities": {},
            },
        },
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
        {"id": 3, "method": "resources/read", "params": {"uri": uri}},
        {"id": 4, "method": "tools/call", "params": {"name": "open_panel", "arguments": {}}},
    ]
    result = subprocess.run(
        [folder / "start"],
        input="".join(json.dumps(dict(m, jsonrpc="2.0")) + "\n" for m in stream),
        timeout=10,
        text=True,
        capture_output=True,
        check=True,
    )
    replies = {r["id"]: r.get("result", {}) for r in map(json.loads, result.stdout.splitlines())}
    tools = {t["name"]: t for t in replies[2]["tools"]}
    meta = tools.get("open_panel", {}).get("_meta", {})
    page = replies[3].get("contents", [{}])[0]
    html = page.get("text", "")
    if not (
        replies[1]["serverInfo"]["version"] == VERSION
        and meta.get("ui", {}).get("resourceUri") == uri
        and {"type": "thread"} in meta.get("openai/ui", {}).get("entrypoints", [])
        and page.get("uri") == uri
        and page.get("mimeType") == "text/html;profile=mcp-app"
        and page.get("name") == f"增强 Prompt · {VERSION}"
        and f"Codex · {VERSION}" in html
        and 'id="provider-open"' in html
        and "跟随 Codex" in html
        and {"panel_settings", "panel_generate", "panel_context", "panel_review"} <= tools.keys()
        and replies[4].get("structuredContent", {}).get("version") == VERSION
    ):
        raise RuntimeError("Panel version, thread entrypoint or model settings mismatch. 请重新安装。")


def check_cache(source, cached):
    # Check before running the cached entrypoint, including same-version reinstalls.
    for rel in RUNTIME:
        if PLUGIN not in rel.parents:
            continue
        name = rel.relative_to(PLUGIN)
        copy = cached / name
        if (
            not copy.is_file()
            or copy.resolve() != copy
            or copy.read_bytes() != (source / name).read_bytes()
        ):
            raise RuntimeError(
                f"Plugin cache differs from installed source ({name}). 请重新运行 sh install.sh"
            )
    smoke(cached)
    print(f"Panel OK / 右侧入口及模型设置资源通过检查 · {VERSION}")


def copy_runtime(stage):
    for rel in RUNTIME:
        source = ROOT / rel
        if not source.is_file() or source.resolve() != source:
            raise RuntimeError(f"Missing or linked package file: {rel}")
        dest = stage / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    (stage / PLUGIN / "start").chmod(0o700)
    (stage / ".managed").touch()
    smoke(stage / PLUGIN)


def verify(target):
    record = installed()
    if not record or not record["enabled"] or record.get("version") != VERSION:
        raise RuntimeError("Codex did not enable the requested version.")
    if Path(record["source"]["path"]).resolve() != target / PLUGIN:
        raise RuntimeError("Codex reports another plugin source.")
    print(f"Enabled / 已启用 {IDENTITY} {VERSION}")


def install(base, target, registered):
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = base / "install.lock"
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(dir=base) as temp:
            stage = Path(temp) / "next"
            backup = Path(temp) / "previous"
            copy_runtime(stage)
            if target.exists():
                target.rename(backup)
            try:
                stage.rename(target)
                if not registered:
                    run("plugin", "marketplace", "add", str(target), "--json")
                report = json.loads(run("plugin", "add", IDENTITY, "--json"))
                verify(target)
                check_cache(target / PLUGIN, Path(report["installedPath"]).resolve())
            except Exception:
                if target.exists():
                    target.rename(stage)
                if backup.exists():
                    backup.rename(target)
                if registered and target.exists():
                    run("plugin", "add", IDENTITY, "--json")
                elif not registered and any(
                    s["name"] == MARKET and Path(s["root"]).resolve() == target for s in sources()
                ):
                    if installed():
                        run("plugin", "remove", IDENTITY)
                    run("plugin", "marketplace", "remove", MARKET)
                raise
    finally:
        lock.rmdir()
    print(f"Open a new Codex chat / 新建对话 → 右侧「＋」→「增强 Prompt · {VERSION}」")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--check", action="store_true", help="verify installation without running a model"
    )
    options.add_argument(
        "--uninstall", action="store_true", help="remove this managed install, keep templates"
    )
    args = parser.parse_args()
    if not shutil.which("codex"):
        raise RuntimeError(
            "Install Codex CLI with plugin support first. 请先安装支持插件的 Codex CLI。"
        )
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
    base = home / "prompt-assistant"
    target = base / "marketplace"
    current = next((s for s in sources() if s["name"] == MARKET), None)
    if current and (
        Path(current["root"]).resolve() != target
        or current.get("marketplaceSource", {}).get("sourceType") != "local"
    ):
        raise RuntimeError(
            "Another prompt-workbench is registered. 已有同名来源，未修改。See README → 0.7.0."
        )
    if (
        base.is_symlink()
        or target.is_symlink()
        or (target.exists() and not (target / ".managed").is_file())
    ):
        raise RuntimeError("Refusing to replace an unmanaged directory. 未接管已有目录。")
    if target.exists():
        allowed = set(RUNTIME) | {Path(".managed")}
        for path in target.rglob("*"):
            if path.is_symlink() or (not path.is_dir() and path.relative_to(target) not in allowed):
                raise RuntimeError("Unexpected files in managed marketplace. 请先备份并移出额外文件。")
    if args.check:
        if not current:
            raise RuntimeError("Not installed. 请运行 sh install.sh")
        verify(target)
        check_cache(target / PLUGIN, home / "plugins" / "cache" / MARKET / PLUGIN.name / VERSION)
        print("MCP handshake OK. No model called. 已打开的旧对话可能仍在使用旧进程。")
    elif args.uninstall:
        if (base / "install.lock").exists():
            raise RuntimeError("An installation is in progress.")
        if current:
            if installed():
                run("plugin", "remove", IDENTITY)
            run("plugin", "marketplace", "remove", MARKET)
        if target.exists():
            shutil.rmtree(target)
        print("Uninstalled. 本机模板已保留。")
    else:
        install(base, target, bool(current))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(f"Prompt Assistant: {exc}")
