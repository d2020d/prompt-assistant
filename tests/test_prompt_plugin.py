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
import credentials
import library_store as store
import prompt_core as core
import providers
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
        prefs = patch.object(providers, "location", return_value=self.path.parent / "model.json")
        prefs.start()
        self.addCleanup(prefs.stop)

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
        self.assertEqual(page["uri"], f"ui://prompt-assistant/{server.VERSION}/panel.html")
        self.assertIn(f"Codex · {server.VERSION}", page["text"])
        manifest = json.loads((PLUGIN / "plugin.json").read_text())
        label = manifest["extensions"]["com.openai"]["interface"]["displayName"]
        self.assertEqual(label, f"增强 Prompt · {server.VERSION}")
        self.assertEqual(page["name"], label)
        self.assertIn(f"<title>{label}</title>", page["text"])
        legacy = server.dispatch("resources/read", {"uri": server.LEGACY_URI})["contents"][0]
        self.assertEqual(legacy["uri"], server.LEGACY_URI)
        self.assertEqual(legacy["text"], page["text"])
        with self.assertRaises(ValueError):
            server.dispatch("resources/read", {"uri": "ui://prompt-assistant/unknown/panel.html"})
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
        self.assertEqual(panel["structuredContent"]["version"], server.VERSION)
        with patch.object(
            codex_host, "history", return_value={"thread": {"id": A, "preview": "private-canary"}}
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

    def test_only_current_until_requested(self):
        with patch.object(
            codex_host,
            "history",
            side_effect=[
                {"thread": {"id": A, "name": "test@example.org"}},
                {"thread": {"id": A}},
                {"data": [{"id": B}]},
            ],
        ) as read:
            result = server.execute("panel_context", {"useContext": True}, A)
            self.assertEqual(result["conversations"], [{"id": A, "title": "[已遮蔽]"}])
            read.assert_called_once_with("thread/read", {"threadId": A, "includeTurns": False})
            full = server.execute("panel_context", {"useContext": True, "recent": True}, A)
            self.assertEqual([x["id"] for x in full["conversations"]], [A, B])
            self.assertFalse(full["currentOnly"])

    def test_thread_detection(self):
        with patch.object(
            codex_host, "history", return_value={"thread": {"id": A}, "data": [{"id": B}, {"id": A}]}
        ):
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

    def test_model_preference(self):
        self.assertEqual(providers.read(), providers.DEFAULT)
        self.assertFalse(providers.location().exists())
        config = {
            "provider": "custom",
            "baseURL": "https://example.com/v1/",
            "protocol": "responses",
            "model": "test",
        }
        with patch.object(credentials, "keychain", return_value="private-token") as key:
            result = server.execute("panel_settings", dict(action="save", **config), None)
            key.assert_called_once_with("https://example.com/v1")
        self.assertEqual(providers.location().stat().st_mode & 0o777, 0o600)
        self.assertNotIn("private-token", providers.location().read_text())
        self.assertNotIn("private-token", json.dumps(result))
        self.assertEqual(server.execute("panel_settings", {"action": "read"}, None), result)
        with (
            patch.object(codex_host, "messages") as history,
            patch.object(codex_host, "generate") as cli,
        ):
            with self.assertRaisesRegex(ValueError, "变更"):
                server.execute(
                    "panel_generate", {"mode": "suggest", "useContext": True, "threadId": A}, A
                )
            history.assert_not_called()
            with patch.object(providers, "generate", return_value="建议") as generate:
                history.return_value = [{"role": "user", "text": "仅供测试"}]
                args = {
                    "mode": "suggest",
                    "useContext": True,
                    "threadId": A,
                    "target": result["target"],
                }
                review = server.execute("panel_review", args, A)
                out = server.execute(
                    "panel_generate", dict(args, review=review["review"], include=[0]), A
                )
                self.assertEqual(out["contextCount"], 1)
                self.assertEqual(generate.call_args.args[2], {"history": history.return_value})
            with (
                patch.object(providers, "generate", side_effect=ValueError("API offline")),
                self.assertRaisesRegex(ValueError, "offline"),
            ):
                server.execute(
                    "panel_generate",
                    {"mode": "enhance", "draft": "示例", "target": result["target"]},
                    A,
                )
            cli.assert_not_called()
        restored = server.execute("panel_settings", {"action": "save", "provider": "codex"}, None)
        self.assertEqual(restored["target"], "codex")
        self.assertEqual(restored["model"], "test")
        with self.assertRaisesRegex(ValueError, "变更"):
            providers.selected(result["target"])

    def test_corrupt_preference_fails_closed(self):
        providers.location().write_text("{")
        with (
            patch.object(codex_host, "generate") as cli,
            self.assertRaisesRegex(ValueError, "重新保存"),
        ):
            server.execute("panel_generate", {"mode": "enhance", "draft": "示例"}, A)
        cli.assert_not_called()
        server.execute("panel_settings", {"action": "save", "provider": "codex"}, None)
        self.assertEqual(providers.read(), providers.DEFAULT)

    def test_endpoint_and_credentials(self):
        for url in [
            "http://example.com",
            "https://user@example.com",
            "https://host/v1?query=1",
            "https://host/#fragment",
            "http://localhost.example.com",
            "http://127.0.0.1:0",
            "file:///tmp/path",
            "https://host/v1/responses",
            "https://host/../v1",
            "",
        ]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                providers.base_url(url)
        for url in ["https://example.com/v1", "http://localhost:9000/v1", "http://[::1]:9000/v1"]:
            self.assertEqual(providers.base_url(url + "/"), url)
        with self.assertRaises(ValueError):
            server.execute("panel_settings", {"action": "key", "apiKey": "not-accepted"}, None)
        with (
            patch.object(credentials, "keychain", side_effect=ValueError("missing")),
            self.assertRaises(ValueError),
        ):
            server.execute(
                "panel_settings",
                {
                    "action": "save",
                    "provider": "custom",
                    "baseURL": "https://example.com",
                    "model": "demo",
                },
                None,
            )
        self.assertFalse(providers.location().exists())

    def test_api_wire_format(self):
        profile = {"baseURL": "https://example.com/v1", "model": "example", "provider": "custom"}
        for protocol, response, path in [
            (
                "chat",
                {"choices": [{"message": {"content": " 已改写 "}, "finish_reason": "stop"}]},
                "/v1/chat/completions",
            ),
            (
                "responses",
                {
                    "output": [
                        {"type": "reasoning"},
                        {"type": "message", "content": [{"type": "output_text", "text": "已改写"}]},
                    ]
                },
                "/v1/responses",
            ),
        ]:
            with (
                patch.object(credentials, "keychain", return_value="test-secret"),
                patch("http.client.HTTPSConnection") as conn,
            ):
                client = conn.return_value
                reply = client.getresponse.return_value
                reply.status = 200
                reply.read.return_value = json.dumps(response).encode()
                payload = {"draft": "示例", "history": []}
                self.assertEqual(
                    providers.generate(dict(profile, protocol=protocol), "规则", payload), "已改写"
                )
                args, kwargs = client.request.call_args
                self.assertEqual(args[:2], ("POST", path))
                self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-secret")
                packet = json.loads(args[2])
                self.assertEqual(packet["model"], "example")
                self.assertFalse(packet["stream"])
                if protocol == "responses":
                    self.assertFalse(packet["store"])
                    self.assertEqual(packet["instructions"], "规则")
                    self.assertEqual(json.loads(packet["input"]), payload)
                else:
                    self.assertEqual(packet["messages"][0], {"role": "system", "content": "规则"})
                    self.assertEqual(json.loads(packet["messages"][1]["content"]), payload)
                client.close.assert_called_once()

    def test_no_redirect_or_leaked_error(self):
        settings = {
            "action": "test",
            "provider": "custom",
            "baseURL": "https://example.com/v1",
            "model": "test",
        }
        for status in [200, 301, 307, 401, 429, 500]:
            with (
                patch.object(credentials, "keychain", return_value="test-secret"),
                patch("http.client.HTTPSConnection") as conn,
            ):
                reply = conn.return_value.getresponse.return_value
                reply.status = status
                reply.read.return_value = b'{"choices":[{"message":{"content":"test-secret"}}]}'
                result = server.dispatch(
                    "tools/call", {"name": "panel_settings", "arguments": settings}
                )
                self.assertTrue(result["isError"])
                self.assertNotIn("test-secret", json.dumps(result))
                self.assertEqual(conn.return_value.request.call_count, 1)
                self.assertFalse(providers.location().exists())

    def test_reject_nontext_or_partial_api_result(self):
        for protocol, reply in [
            ("chat", {"choices": [{"finish_reason": "length", "message": {"content": "cut"}}]}),
            ("chat", {"choices": [{"message": {"content": "x", "tool_calls": [{}]}}]}),
            ("responses", {"status": "incomplete", "output": []}),
            ("responses", {"output": [{"type": "function_call"}]}),
            ("responses", {}),
        ]:
            with self.assertRaises(ValueError):
                providers.extract(reply, protocol)

    def test_minimum_template_access(self):
        for i in range(55):
            store.run("save", dict(name=f"模板{i}", tags="日志，工作", body=f"独立内容{i} {{参数}}"))
        tags = server.execute("panel_library", {"action": "tags"}, None)
        self.assertEqual(set(tags["tags"]), {"日志", "工作"})
        self.assertNotIn("独立内容", json.dumps(tags, ensure_ascii=False))
        first = store.run("list", {})
        last = store.run("list", {"offset": 50})
        self.assertEqual((first["total"], len(first["items"]), len(last["items"])), (55, 50, 5))
        self.assertNotIn("独立内容", json.dumps(first, ensure_ascii=False))
        entry = first["items"][0]["entry"]
        self.assertNotIn("body", entry)
        version = {k: entry[k] for k in ("id", "revision")}
        detail = store.run("get", version)
        self.assertIn("独立内容", detail["entry"]["body"])
        conflict = store.run("save", {"name": entry["name"], "body": "其他内容"})
        self.assertNotIn("body", conflict["conflict"])
        store.run("pin", dict(version, pinned=True))
        with self.assertRaises(ValueError):
            store.run("get", version)

    def test_snapshot_is_masked_single_use_and_excludes_unselected(self):
        args = dict(mode="suggest", target="codex", threadId=A, useContext=True)
        history = [
            dict(role="user", text="用户 example@example.com"),
            dict(role="assistant", text="未选中"),
        ]
        with (
            patch.object(codex_host, "messages", return_value=history) as fetch,
            patch.object(codex_host, "generate", return_value="建议") as generate,
        ):
            review = server.execute("panel_review", args, A)
            generate.assert_not_called()
            self.assertNotIn("example.com", json.dumps(review))
            history[0]["text"] = "预览后变更"
            accepted = dict(args, review=review["review"], include=[0])
            server.execute("panel_generate", accepted, A)
            fetch.assert_called_once()
            self.assertEqual(generate.call_args.args[1]["history"], review["items"][:1])
            with self.assertRaises(ValueError):
                server.execute("panel_generate", accepted, A)
            generate.assert_called_once()

    def test_review_constraints(self):
        args = dict(mode="suggest", target="codex", threadId=A, useContext=True)
        with (
            patch.object(codex_host, "messages", return_value=[dict(role="user", text="原文")]),
            patch.object(codex_host, "generate") as model,
        ):
            for fields, host in [
                ({}, B),
                ({"include": []}, A),
                ({"threadId": B}, A),
                ({"include": [1]}, A),
                ({"useContext": False}, A),
            ]:
                rev = server.execute("panel_review", args, A)
                request = dict(args, review=rev["review"], include=[0])
                with self.assertRaises(ValueError):
                    server.execute("panel_generate", {**request, **fields}, host)
            rev = server.execute("panel_review", args, A)
            with (
                patch.object(server.time, "monotonic", return_value=10**12),
                self.assertRaises(ValueError),
            ):
                server.execute("panel_generate", dict(args, review=rev["review"], include=[0]), A)
            model.assert_not_called()

    def test_sensitive_rules(self):
        import privacy

        token = "sk-" + "a" * 32
        for v in (
            token,
            "password=" + "t" * 12,
            "Bearer " + "C" * 24,
            "person@example.com",
            "-----BEGIN " + "PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----",
        ):
            self.assertNotIn(v, privacy.redact("整理 " + v))
        self.assertEqual(privacy.redact("查看 /tmp/demo 上周日志"), "查看 /tmp/demo 上周日志")
        self.assertNotIn(token, core.prepare({"draft": "请检查 " + token}, [], False)[1]["draft"])
        self.assertNotIn(token, core.bounded([dict(role="user", text="查 " + token)], True)[0]["text"])

    def test_misplaced_secret_rejected(self):
        value = "sk-" + "k" * 24
        with (
            patch.object(credentials, "keychain") as kc,
            patch.object(credentials, "enter_key") as enter,
        ):
            for fields in [
                dict(action="key", baseURL="https://example.com/" + value),
                dict(action="save", baseURL="https://example.com", model=value, provider="custom"),
            ]:
                r = server.dispatch("tools/call", dict(name="panel_settings", arguments=fields))
                self.assertTrue(r["isError"])
                self.assertNotIn(value, json.dumps(r))
            kc.assert_not_called()
            enter.assert_not_called()
            self.assertFalse(providers.location().exists())

    def test_clear_connection_and_separate_key_removal(self):
        config = dict(
            provider="custom", baseURL="https://example.com/v1", model="model", protocol="chat"
        )
        providers.save(config)
        with patch.object(credentials, "remove_key") as remove:
            for action in ("clear", "deleteKey"):
                with self.assertRaises(ValueError):
                    providers.settings({"action": action})
            self.assertEqual(
                providers.settings(dict(action="clear", confirmed=True))["provider"], "codex"
            )
            remove.assert_not_called()
            self.assertFalse(providers.location().exists())
            providers.save(config)
            result = providers.settings(
                dict(action="deleteKey", confirmed=True, baseURL=config["baseURL"])
            )
            remove.assert_called_once_with(config["baseURL"])
            self.assertEqual(result["provider"], "codex")

    def test_key_dialog_and_cancel(self):
        with (
            patch.object(credentials, "keychain") as key,
            patch.object(
                subprocess, "run", return_value=subprocess.CompletedProcess([], 1, stdout=b"")
            ) as run,
        ):
            base = "https://example.com/v1"
            with self.assertRaises(ValueError):
                credentials.remove_key(base)
            self.assertNotIn(base, run.call_args.args[0])
            self.assertIn(base.encode(), run.call_args.kwargs["input"])
            key.assert_not_called()

    def test_cli_environment_whitelist(self):
        import os

        with patch.dict(
            os.environ,
            dict(
                HOME="/tmp", UNRELATED_CREDENTIAL="fake", NODE_OPTIONS="unexpected", CODEX_THREAD_ID=A
            ),
            clear=True,
        ):
            self.assertEqual(codex_host.child_env(), {"HOME": "/tmp"})

    def test_unknown_db_version(self):
        with sqlite3.connect(self.path) as db:
            db.execute("PRAGMA user_version = 2")
        with self.assertRaises(ValueError):
            store.run("list", {})
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
