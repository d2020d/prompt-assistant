"""Install from the ZIP in a scratch Codex home and verify real app-server calls."""

import json
import os
import subprocess
import tempfile
import shutil
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


VERSION = json.loads((ROOT / "plugins/prompt-assistant/plugin.json").read_text())["version"]


def verify(process, cwd):
    def send(method, params, number=None):
        data = {"method": method, "params": params}
        if number is not None:
            data["id"] = number
        print(json.dumps(data), file=process.stdin, flush=True)
        if number is None:
            return
        for line in process.stdout:
            response = json.loads(line)
            if response.get("id") == number:
                if "error" in response:
                    raise RuntimeError(response["error"])
                return response["result"]
        raise RuntimeError("Codex App Server closed unexpectedly")

    send(
        "initialize",
        {
            "clientInfo": {"name": "prompt_check", "version": "1.0"},
            "capabilities": {"experimentalApi": True},
        },
        1,
    )
    send("initialized", {})
    groups = send("skills/list", {"cwds": [str(cwd)], "forceReload": True}, 2)["data"]
    assert any(
        "prompt-assistant" in skill["name"] and skill["enabled"]
        for group in groups
        for skill in group["skills"]
    )
    ids = set()
    for i in (10, 20):
        # No turn/start. The temporary threads never receive prompts.
        tid = send(
            "thread/start",
            {"ephemeral": True, "sandbox": "read-only", "approvalPolicy": "never", "cwd": str(cwd)},
            i,
        )["thread"]["id"]
        ids.add(tid)
        servers = send("mcpServerStatus/list", {"threadId": tid}, i + 1)["data"]
        service = next(s for s in servers if s["pluginId"] == "prompt-assistant@prompt-workbench")
        meta = service["tools"]["open_panel"]["_meta"]
        assert service["tools"]["open_panel"]["title"] == f"增强 Prompt · {VERSION}"
        assert meta["openai/ui"]["entrypoints"] == [{"type": "thread"}]
        assert meta["ui"]["resourceUri"] == f"ui://prompt-assistant/{VERSION}/panel.html"
        assert {"panel_settings", "panel_review"} <= service["tools"].keys()
        target = {"threadId": tid, "server": service["name"]}
        resource = send("mcpServer/resource/read", dict(target, uri=meta["ui"]["resourceUri"]), i + 2)
        page = resource["contents"][0]
        assert page["uri"] == meta["ui"]["resourceUri"]
        assert "ui/initialize" in page["text"] and f"Codex · {VERSION}" in page["text"]
        assert 'id="provider-open"' in page["text"] and "跟随 Codex" in page["text"]
        assert 'id="review-send"' in page["text"] and 'id="provider-clear"' in page["text"]
        assert "__PRIVACY_RULES__" not in page["text"]
        opened = send("mcpServer/tool/call", dict(target, tool="open_panel", arguments={}), i + 3)
        assert opened["structuredContent"]["threadBound"] is True
        assert opened["structuredContent"]["version"] == VERSION
        config = send(
            "mcpServer/tool/call",
            dict(target, tool="panel_settings", arguments={"action": "read"}),
            i + 4,
        )
        assert config["structuredContent"]["provider"] == "codex"
        assert tid not in json.dumps(opened)
    assert len(ids) == 2
    print(
        "PASS • installed skill, tool discovery, thread entrypoint, MCP App HTML and two thread bindings"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="prompt test ") as folder:
        work = Path(folder).resolve()
        home = work / "codex"
        home.mkdir()
        user = work / "user"
        user.mkdir()
        env = {"PATH": os.environ["PATH"], "HOME": str(user), "CODEX_HOME": str(home)}
        # No credentials or personal Codex data in this integration test.
        source = work / "prompt-assistant"
        managed = home / "prompt-assistant/marketplace"

        def install(*args, root=source, success=True):
            result = subprocess.run(
                ["sh", str(root / "install.sh"), *args], cwd=work, env=env, timeout=120
            )
            assert (result.returncode == 0) == success

        archive = subprocess.check_output(
            ["python3", "scripts/package-plugin.py"], cwd=ROOT, text=True
        ).strip()
        subprocess.run(["unzip", "-q", archive], cwd=work, check=True)
        primary = source / "plugins/prompt-assistant/plugin.json"
        current = primary.read_text()
        earlier = json.loads(current)
        earlier["version"] = "0.7.0"
        primary.write_text(json.dumps(earlier))
        install()
        db = (
            user
            / (
                "Library/Application Support/Codex Prompt Enhancer"
                if sys.platform == "darwin"
                else ".local/share/prompt-assistant"
            )
            / "prompt-library.sqlite3"
        )
        db.parent.mkdir(parents=True, exist_ok=True)
        db.write_bytes(b"preserve-this-file")
        primary.write_text(current)
        install()
        install()
        cache = home / "plugins/cache/prompt-workbench/prompt-assistant" / VERSION
        cached_ui = cache / "web/index.html"
        cached_ui.write_text("stale panel")
        install("--check", success=False)
        install()
        assert (
            cached_ui.read_bytes() == (source / "plugins/prompt-assistant/web/index.html").read_bytes()
        )
        extra = managed / "extra.txt"
        extra.write_text("do not remove")
        install("--uninstall", success=False)
        assert extra.read_text() == "do not remove"
        extra.unlink()
        shutil.rmtree(source)
        install("--check", root=managed)
        assert db.read_bytes() == b"preserve-this-file"
        with subprocess.Popen(
            ["codex", "app-server", "--stdio"],
            cwd=work,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        ) as process:
            timeout = threading.Timer(60, process.kill)
            timeout.start()
            try:
                verify(process, work)
            finally:
                timeout.cancel()
                process.terminate()
                try:
                    process.wait(8)
                except subprocess.TimeoutExpired:
                    process.kill()

        install("--uninstall", root=managed)
        assert not managed.exists() and db.read_bytes() == b"preserve-this-file"
        assert "prompt-workbench" not in (home / "config.toml").read_text()
        print(
            "PASS • upgrade, reinstall, extra-file guard, source removal, uninstall, library preservation"
        )
