import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/prompt-assistant"
sys.path.insert(0, str(PLUGIN))
import codex_host
import library_store as store
import prompt_core as core
import server

A = "11111111-1111-1111-1111-111111111111"
B = "22222222-2222-2222-2222-222222222222"


class PluginTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        local = patch.object(store, "location", return_value=self.path)
        local.start()
        self.addCleanup(local.stop)

    def test_protocol(self):
        methods = ["initialize", "notifications/initialized", "tools/list", "resources/read", "ping"]
        stream = [
            {
                "method": m,
                "jsonrpc": "2.0",
                "params": {"uri": server.URI},
                **({} if i == 1 else {"id": i}),
            }
            for i, m in enumerate(methods)
        ]
        process = subprocess.run(
            [PLUGIN / "start"],
            input="".join(json.dumps(m) + "\n" for m in stream),
            text=True,
            check=True,
            capture_output=True,
            timeout=10,
        )
        results = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertEqual([r["id"] for r in results], [0, 2, 3, 4])
        meta = results[1]["result"]["tools"][0]["_meta"]
        self.assertEqual(meta["openai/ui"]["entrypoints"], [{"type": "thread"}])
        page = results[2]["result"]["contents"][0]
        self.assertEqual(page["uri"], meta["ui"]["resourceUri"])
        self.assertIn("ui/initialize", page["text"])
        self.assertNotIn("127.0.0.1", page["text"])

    def test_no_history_default(self):
        with (
            patch.object(codex_host, "history") as read,
            patch.object(codex_host, "generate", return_value="结果") as model,
        ):
            result = server.execute("panel_generate", {"mode": "enhance", "draft": "整理日志"}, A)
            read.assert_not_called()
            self.assertEqual(result["contextCount"], 0)
            self.assertIn("商品运营", model.call_args.args[0])
            self.assertFalse(self.path.exists())

    def test_explicit_context_only(self):
        with (
            patch.object(codex_host, "history") as read,
            patch.object(codex_host, "generate") as generate,
        ):
            for args in (
                {"mode": "suggest", "threadId": A},
                {"mode": "enhance", "draft": "样例", "threadId": A, "useContext": False},
                {"mode": "suggest", "useContext": True},
                {"mode": "enhance", "draft": "样例", "threadId": A, "expected": B, "useContext": True},
            ):
                with self.assertRaises(ValueError):
                    server.execute("panel_generate", args, A)
            for args in ({}, {"useContext": False}):
                with self.assertRaises(ValueError):
                    server.execute("panel_context", args, A)
            read.assert_not_called()
            generate.assert_not_called()

    def test_no_private_preview(self):
        panel = server.dispatch("tools/call", {"name": "open_panel", "_meta": {"threadId": A}})
        self.assertNotIn(A, json.dumps(panel))
        self.assertTrue(panel["structuredContent"]["threadBound"])
        with patch.object(
            codex_host, "history", return_value={"data": [{"id": A, "preview": "private-canary"}]}
        ):
            data = server.execute("panel_context", {"useContext": True}, A)
        self.assertNotIn("private-canary", json.dumps(data))
        self.assertEqual(data["active"], A)
        for tool in server.TOOLS:
            if tool["name"].startswith("panel_"):
                self.assertEqual(tool["_meta"]["ui"]["visibility"], ["app"])

    def test_provider_isolation(self):
        output = json.dumps(
            {"type": "item.completed", "item": {"type": "agent_message", "text": "已改写"}}
        )
        with (
            patch.object(codex_host, "cli", return_value="codex"),
            patch.object(
                subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=output)
            ) as run,
        ):
            text = codex_host.generate("test", {"draft": "sample-canary"})
        self.assertEqual(text, "已改写")
        cmd = run.call_args.args[0]
        self.assertNotIn("sample-canary", " ".join(cmd))
        self.assertIn("sample-canary", run.call_args.kwargs["input"])
        self.assertIn("--ephemeral", cmd)
        self.assertIn("read-only", cmd)
        self.assertNotIn("CODEX_THREAD_ID", run.call_args.kwargs["env"])

    def test_invalid_arguments(self):
        for data in (
            {"threadId": A, "draft": "示例"},
            {"draft": "a"},
            {"draft": "x" * 4001},
            {"domain": "other", "draft": "draft"},
        ):
            self.assertTrue(
                server.dispatch("tools/call", {"name": "enhance_prompt", "arguments": data})["isError"]
            )

    def test_thread_detection(self):
        with patch.object(codex_host, "history", return_value={"data": [{"id": B}, {"id": A}]}):
            self.assertEqual(codex_host.conversations(A)["active"], A)
            self.assertIsNone(codex_host.conversations(None)["active"])
        with patch.object(codex_host, "history") as read, self.assertRaises(ValueError):
            codex_host.messages(A, A, B)
        read.assert_not_called()

    def test_history(self):
        items = [
            {"type": "userMessage", "content": [{"type": "text", "text": "目标"}]},
            {"type": "agentMessage", "phase": "commentary", "text": "进度"},
            {"type": "commandExecution", "text": "command"},
            {"type": "agentMessage", "phase": "final_answer", "text": "结果"},
        ]
        with patch.object(codex_host, "history", return_value={"data": [{"items": items}]}):
            msgs = codex_host.messages(A, A, A)
        self.assertEqual([m["text"] for m in msgs], ["目标", "结果"])
        self.assertEqual(len(core.bounded(msgs, False)), 1)
        self.assertEqual(len(core.bounded(msgs, True)), 2)
        for suggest, limit, total in [(False, 5, 1200), (True, 12, 6000)]:
            parts = core.bounded([{"role": "user", "text": "X" * 2000}] * 20, suggest)
            self.assertLessEqual(len(parts), limit)
            self.assertEqual(sum(len(p["text"]) for p in parts), total)
        with self.assertRaises(ValueError):
            core.prepare({}, [], True)
        with self.assertRaises(ValueError):
            core.finish("NO_SUGGESTION", {})

    def test_library(self):
        fields = {"name": "Ａbc", "tags": "测试", "body": "{{关键词}} 与 {{关键词}}", "pinned": True}
        self.assertTrue(server.execute("save_template", fields, None)["ok"])
        with self.assertRaises(ValueError):
            server.execute("save_template", dict(fields, name="abc"), None)
        (row,) = server.execute("search_templates", {"query": "测试"}, None)["items"]
        self.assertNotIn("body", row)
        version = {k: row[k] for k in ("id", "revision")}
        self.assertEqual(server.execute("render_template", version, None)["missing"], ["关键词"])
        values = dict(version, values={"关键词": "示例"})
        self.assertEqual(store.run("render", values)["text"], "示例 与 示例")
        self.assertTrue(store.run("list", {})["items"][0]["entry"]["lastUsed"])
        store.run("replaceBody", dict(version, body="已修改"))
        with self.assertRaises(ValueError):
            store.run("delete", version)
        store.run("delete", dict(version, revision=2))
        self.assertEqual(store.run("list", {})["items"], [])

    def test_unknown_db_version(self):
        with sqlite3.connect(self.path) as db:
            db.execute("PRAGMA user_version = 2")
        with self.assertRaises(ValueError):
            store.run("list", {})
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
