"""Panel model preferences and non-streaming OpenAI-compatible requests."""

import hashlib
import http.client
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import credentials
from privacy import safe_setting

DEFAULT = {"provider": "codex", "baseURL": "", "model": "", "protocol": "chat"}
PATHS = {"chat": "/chat/completions", "responses": "/responses"}
MAX_RESPONSE = 2 * 1024 * 1024


def location():
    folder = (
        "Library/Application Support/Prompt Assistant"
        if sys.platform == "darwin"
        else ".config/prompt-assistant"
    )
    return Path.home() / folder / "model.json"


def base_url(value):
    value = safe_setting(value.strip().rstrip("/"))
    if not re.fullmatch(r"[a-zA-Z0-9.:/\[\]_-]{1,400}", value):
        raise ValueError("请输入不含凭据、参数和片段的 Base URL。")
    try:
        parsed = urlsplit(value)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise ValueError("请检查域名或端口。") from None
    if not host or port == 0 or parsed.netloc.endswith(":"):
        raise ValueError("请检查 API 地址和端口。")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and host in ("127.0.0.1", "localhost", "::1")
    ):
        raise ValueError("远程 API 请使用 HTTPS，HTTP 仅限本机回环地址。")
    if any(x in (".", "..") for x in parsed.path.split("/")) or "//" in parsed.path:
        raise ValueError("请检查 Base URL 路径。")
    if parsed.path.endswith(tuple(PATHS.values())):
        raise ValueError("只填 Base URL，末尾无需填写具体接口路径。")
    return parsed._replace(netloc=parsed.netloc.lower()).geturl()


def profile(fields):
    model = safe_setting(fields.get("model", "").strip())
    protocol = fields.get("protocol", "chat")
    if not re.fullmatch(r"[a-zA-Z0-9._:/@+-]{1,160}", model) or protocol not in PATHS:
        raise ValueError("请检查模型 ID 和接口类型。")
    return {
        "provider": "custom",
        "baseURL": base_url(fields.get("baseURL", "")),
        "model": model,
        "protocol": protocol,
    }


def read():
    try:
        obj = json.loads(location().read_text(encoding="utf8"))
        if not isinstance(obj, dict) or obj.get("provider") not in ("codex", "custom"):
            raise ValueError()
        if obj["provider"] == "codex" and not obj.get("baseURL"):
            return DEFAULT.copy()
        return dict(profile(obj), provider=obj["provider"])
    except FileNotFoundError:
        return DEFAULT.copy()
    except (AttributeError, OSError, TypeError, ValueError):
        raise ValueError("模型设置无法读取，请在「模型设置」重新保存。") from None


def token(settings):
    if settings["provider"] == "codex":
        return "codex"
    return hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()


def save(settings):
    path = location()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False, encoding="utf8") as out:
        try:
            json.dump(settings, out)
            out.flush()
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)


def settings(args):
    action = args["action"]
    if action in ("clear", "deleteKey"):
        if not args.get("confirmed"):
            raise ValueError("请先确认清除范围。")
        if action == "clear":
            location().unlink(missing_ok=True)
        else:
            base = base_url(args.get("baseURL", ""))
            credentials.remove_key(base)
            value = read()
            if value["baseURL"] == base and value["provider"] == "custom":
                save(dict(value, provider="codex"))
        value = read()
        return dict(value, target=token(value))
    if action == "key":
        credentials.enter_key(base_url(args.get("baseURL", "")))
        return {"ok": True}
    if action == "read":
        value = read()
    elif action == "save" and args.get("provider") == "codex":
        try:
            value = dict(read(), provider="codex")
        except ValueError:
            value = DEFAULT.copy()
        save(value)
    elif args.get("provider") == "custom":
        value = profile(args)
        if action == "test":
            generate(value, "Reply only with OK.", {"draft": "OK"})
            return {"ok": True}
        credentials.keychain(value["baseURL"])
        save(value)
    else:
        raise ValueError("请选择模型模式。")
    return dict(value, target=token(value))


def selected(expected):
    value = read()
    if expected != token(value):
        raise ValueError("模型设置已变更，请打开「模型设置」核对后再生成。")
    return value


def extract(reply, protocol):
    try:
        if protocol == "chat":
            choice = reply["choices"][0]
            if choice.get("finish_reason") not in (None, "stop"):
                raise ValueError("模型未完整返回文本，请检查输出限制。")
            message = choice["message"]
            if message.get("tool_calls") or message.get("function_call") or message.get("refusal"):
                raise ValueError("模型没有返回可用的纯文本。")
            text = message["content"]
        else:
            if reply.get("status") not in (None, "completed") or reply.get("error"):
                raise ValueError("模型请求未完成，请检查模型和输出限制。")
            parts = []
            for item in reply["output"]:
                if item["type"] == "reasoning":
                    continue
                if item["type"] != "message" or item.get("role", "assistant") != "assistant":
                    raise ValueError("模型响应包含额外操作，未采用。")
                for block in item["content"]:
                    if block["type"] != "output_text":
                        raise ValueError("模型没有返回可用的纯文本。")
                    parts.append(block["text"])
            text = "".join(parts)
        if isinstance(text, str) and text.strip():
            return text.strip()
    except (AttributeError, IndexError, KeyError, TypeError):
        pass
    raise ValueError("无法解析 API 响应，请核对接口类型和模型 ID。")


def generate(config, instructions, payload):
    base = config["baseURL"]
    key = credentials.keychain(base)
    url = urlsplit(base)
    protocol = config["protocol"]
    content = json.dumps(payload, ensure_ascii=False)
    body = {"model": config["model"], "stream": False}
    if protocol == "chat":
        body["messages"] = [
            {"role": "system", "content": instructions},
            {"role": "user", "content": content},
        ]
    else:
        body.update(instructions=instructions, input=content, store=False)
    # Direct HTTP(S) connection. Do not follow redirects or read proxy environment settings.
    connection = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    host = "127.0.0.1" if url.scheme == "http" and url.hostname == "localhost" else url.hostname
    client = connection(host, url.port, timeout=45)
    try:
        client.request(
            "POST",
            url.path + PATHS[protocol],
            json.dumps(body, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
        )
        response = client.getresponse()
        if response.status != 200:
            reason = {
                401: "请检查 API Key",
                403: "请检查授权范围",
                404: "请检查地址、接口类型和模型",
                429: "请求过多或额度不足",
            }.get(response.status, "请检查服务配置")
            raise ValueError(f"API 返回 HTTP {response.status}，{reason}。")
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("API 响应过大，未采用。")
        try:
            reply = json.loads(raw)
        except (ValueError, RecursionError):
            raise ValueError("API 未返回有效 JSON，请核对地址和接口。") from None
        text = extract(reply, protocol)
        if key in text:
            raise ValueError("响应含敏感字段，已丢弃。")
        return text
    except TimeoutError:
        raise ValueError("API 请求超时，已保留草稿。") from None
    except (OSError, http.client.HTTPException):
        raise ValueError("无法连接 API，请检查服务、地址及证书。") from None
    finally:
        client.close()
