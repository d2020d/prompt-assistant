"""Portable patterns shared by the panel and the local model adapters."""

import re

# Keep these compatible with both Python re and browser RegExp.
RULES = [
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|$)",
    r"(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-|pa-)[a-z0-9_.-]{16,}",
    r"(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[\w-]{35}",
    r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}",
    r"\b(?:bearer|basic)\s+[a-z0-9+/_=.-]{8,}",
    r"""(?:api[_ -]?key|pass(?:word|wd)|access[_-]?token|refresh[_-]?token|token|secret|密码|密钥)["']?\s*[:=：]\s*(?:"[^"\r\n]+"|'[^'\r\n]+'|[^\s,;，；&]+)""",
    r"[?&](?:code|state|key|auth|signature)=[^\s&#]+",
    r"https?://[^\s/@]+@",
    r"[a-z0-9._%+-]{1,64}@[a-z0-9.-]{1,253}\.[a-z]{2,}",
    r"/(?:Users|home)/[^/\s]+",
]
MASK = "[已遮蔽]"
PATTERNS = [re.compile(p, re.I | re.ASCII) for p in RULES]


def redact(text):
    for rule in PATTERNS:
        text = rule.sub(MASK, text)
    return text


def safe_setting(value):
    if redact(value) != value or re.search(
        r"(?:^|[/.:@_-])(?:[a-f0-9]{32,}|[a-zA-Z0-9]{40,})(?:$|[/.])", value, re.I
    ):
        raise ValueError("此字段可能包含凭据，请移除敏感信息后重试。")
    return value
