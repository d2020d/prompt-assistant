"""Codex-specific adapters. Never use the last active thread as a fallback."""

import json
import os
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

from privacy import redact

VERSION = json.loads(Path(__file__).with_name("plugin.json").read_text(encoding="utf8"))["version"]


def child_env():
    allowed = {
        "HOME",
        "PATH",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "USER",
        "LOGNAME",
        "CODEX_HOME",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "NODE_EXTRA_CA_CERTS",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    }
    return {k: v for k, v in os.environ.items() if k in allowed}


def cli():
    for path in (
        shutil.which("codex"),
        Path.home() / ".local/bin/codex",
        "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex",
    ):
        if path and os.access(path, os.X_OK):
            return str(path)
    raise ValueError("找不到 Codex CLI。可先在聊天中使用 $prompt-assistant。")


def thread_id(value):
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        return None


def history(method, params):
    # Only list/read calls. Never start a model turn to retrieve conversation text.
    with subprocess.Popen(
        [cli(), "app-server", "--stdio", "--disable", "plugins"],
        env=child_env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf8",
    ) as process:
        timer = threading.Timer(12, process.kill)
        timer.start()

        def rpc(index, name, args):
            payload = {"method": name, "params": args}
            if index:
                payload["id"] = index
            print(json.dumps(payload), file=process.stdin, flush=True)
            if not index:
                return
            for line in process.stdout:
                reply = json.loads(line)
                if reply.get("id") == index:
                    if "result" in reply:
                        return reply["result"]
                    break
            raise ValueError("无法读取该会话，请在 Codex 中确认会话可用后重试。")

        try:
            rpc(
                1,
                "initialize",
                {
                    "clientInfo": {"name": "prompt_assistant", "version": VERSION},
                    "capabilities": {"experimentalApi": True},
                },
            )
            rpc(None, "initialized", {})
            return rpc(2, method, params)
        finally:
            timer.cancel()
            process.terminate()


def conversations(host_id, recent=False):
    active = thread_id(host_id)
    current = None
    if active:
        try:
            thread = history("thread/read", {"threadId": active, "includeTurns": False})["thread"]
            if thread["id"] == active:
                current = {"id": active, "title": redact(thread.get("name") or "当前会话")[:80]}
        except ValueError:
            pass
    if current and not recent:
        return {"conversations": [current], "active": active, "currentOnly": True}
    page = history(
        "thread/list",
        {
            "limit": 50,
            "sortKey": "updated_at",
            "sortDirection": "desc",
            "modelProviders": [],
            "useStateDbOnly": True,
        },
    )
    rows = [
        {"id": t["id"], "title": redact(t.get("name") or ("未命名会话 · " + t["id"][-8:]))[:80]}
        for t in page["data"]
    ]
    if current and not any(t["id"] == active for t in rows):
        rows.insert(0, current)
    return {
        "conversations": rows,
        "active": active if any(t["id"] == active for t in rows) else None,
        "currentOnly": False,
    }


def messages(selected, expected, host_id):
    if expected and expected != thread_id(host_id):
        raise ValueError("当前会话已变化，请重新开启参考会话。")
    if not thread_id(selected):
        raise ValueError("请选择有效的会话。")
    page = history(
        "thread/turns/list",
        {"threadId": selected, "limit": 5, "sortDirection": "desc", "itemsView": "full"},
    )
    result = []
    for turn in reversed(page["data"]):
        for item in turn["items"]:
            if item["type"] == "userMessage":
                body = "\n".join(c["text"] for c in item["content"] if c["type"] == "text")
                result.append({"role": "user", "text": body})
            elif item["type"] == "agentMessage" and item.get("phase") in (None, "final_answer"):
                result.append({"role": "assistant", "text": item["text"]})
    return result


def generate(instructions, payload):
    """User-initiated panel generation. Keep input off argv and outside the project."""
    with tempfile.TemporaryDirectory(prefix="prompt-assistant-") as work:
        rules = Path(work, "instructions.md")
        rules.write_text(instructions, encoding="utf8")
        cmd = [
            cli(),
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "-c",
            'approval_policy="never"',
            "-c",
            'web_search="disabled"',
            "-c",
            "model_instructions_file=" + json.dumps(str(rules)),
            "-c",
            "suppress_unstable_features_warning=true",
            "-c",
            "project_doc_max_bytes=0",
            "-c",
            "skills.include_instructions=false",
            "-c",
            "skills.bundled.enabled=false",
            "-c",
            'model_reasoning_effort="low"',
        ]
        for feature in (
            "plugins",
            "shell_tool",
            "unified_exec",
            "apps",
            "multi_agent",
            "hooks",
            "image_generation",
            "goals",
            "view_image",
            "skip_host_skill_discovery",
        ):
            cmd.extend(["--enable" if feature == "skip_host_skill_discovery" else "--disable", feature])
        cmd.extend(["--json", "-"])
        try:
            proc = subprocess.run(
                cmd,
                cwd=work,
                env=child_env(),
                text=True,
                encoding="utf8",
                input=json.dumps(payload, ensure_ascii=False),
                capture_output=True,
                timeout=45,
            )
        except subprocess.TimeoutExpired:
            raise ValueError("生成超时，已保留草稿。")
        if proc.returncode:
            raise ValueError(
                "生成失败。请确认 Codex CLI 已登录并可用，或在聊天中使用 $prompt-assistant。"
            )
        output = []
        for line in proc.stdout.splitlines():
            event = json.loads(line)
            if event.get("type") == "item.completed":
                item = event["item"]
                if item["type"] == "agent_message":
                    output.append(item["text"])
                elif item["type"] not in ("reasoning", "warning"):
                    raise ValueError("本次生成包含额外操作，结果未采用。")
        return output[-1].strip() if output else ""
