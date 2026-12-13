"""Local API key entry and storage. No secret arguments in MCP, process lists or config."""

import ctypes as ct
import re
import subprocess
import sys
from contextlib import ExitStack

SERVICE = "Prompt Assistant API"
PROMPT = """
on run
    set targetURL to "__TARGET__"
    set promptText to "请核对 API 地址，再输入密钥。将立即保存到钥匙串，替换此地址的已有密钥。" & return & return & targetURL
    set reply to display dialog promptText with title "增强 Prompt · API Key" default answer "" with hidden answer buttons {"取消", "存入钥匙串"} default button 2 cancel button 1 giving up after 45
    if gave up of reply then return ""
    return text returned of reply
end run
"""


def check_key(value):
    if (
        not value
        or len(value) > 4096
        or not value.isascii()
        or not all(33 <= ord(c) <= 126 for c in value)
    ):
        raise ValueError("API Key 为空或含无效字符，请重新录入。")
    return value


def keychain(base, secret=None, *, delete=False):
    """The generic password account is the complete normalized base URL."""
    if sys.platform != "darwin":
        raise ValueError("自定义 API 的钥匙串功能目前仅支持 macOS。")
    security = ct.CDLL("/System/Library/Frameworks/Security.framework/Security")
    cf = ct.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    ptr = ct.c_void_p

    def function(library, name, result, *args):
        fn = getattr(library, name)
        fn.restype, fn.argtypes = result, args
        return fn

    release = function(cf, "CFRelease", None, ptr)
    string = function(cf, "CFStringCreateWithCString", ptr, ptr, ct.c_char_p, ct.c_uint32)
    data = function(cf, "CFDataCreate", ptr, ptr, ct.c_char_p, ct.c_long)
    dictionary = function(cf, "CFDictionaryCreateMutable", ptr, ptr, ct.c_long, ptr, ptr)
    put = function(cf, "CFDictionarySetValue", None, ptr, ptr, ptr)

    def constant(name):
        return ptr.in_dll(security, name)

    with ExitStack() as resources:

        def own(value):
            if not value:
                raise ValueError("无法创建钥匙串查询。")
            resources.callback(release, value)
            return value

        def make_dict():
            # The stack retains all values for the lifetime of these non-owning dictionaries.
            return own(dictionary(None, 0, None, None))

        query = make_dict()
        put(query, constant("kSecClass"), constant("kSecClassGenericPassword"))
        for field, value in (("kSecAttrService", SERVICE), ("kSecAttrAccount", base)):
            put(query, constant(field), own(string(None, value.encode(), 0x08000100)))
        if delete:
            status = function(security, "SecItemDelete", ct.c_int, ptr)(query)
            if status in (0, -25300):
                return
        elif secret is not None:
            raw = check_key(secret).encode()
            value = own(data(None, raw, len(raw)))
            changes = make_dict()
            put(changes, constant("kSecValueData"), value)
            status = function(security, "SecItemUpdate", ct.c_int, ptr, ptr)(query, changes)
            if status == -25300:
                put(query, constant("kSecValueData"), value)
                status = function(security, "SecItemAdd", ct.c_int, ptr, ptr)(query, None)
            if status == 0:
                return
        else:
            put(query, constant("kSecReturnData"), ptr.in_dll(cf, "kCFBooleanTrue"))
            result = ptr()
            status = function(security, "SecItemCopyMatching", ct.c_int, ptr, ptr)(
                query, ct.byref(result)
            )
            if status == -25300:
                raise ValueError("此地址还没有 API Key，请先录入。")
            if status == 0:
                own(result)
                size = function(cf, "CFDataGetLength", ct.c_long, ptr)(result)
                address = function(cf, "CFDataGetBytePtr", ptr, ptr)(result)
                return check_key(ct.string_at(address, size).decode("utf8"))
        raise ValueError("无法访问 macOS 钥匙串，请确认访问权限。")


DELETE = """
on run
    set msg to "仅删除增强 Prompt 在钥匙串中保存的此地址密钥。此操作无法撤销，不会撤销服务商的密钥。" & return & return & "__TARGET__"
    set reply to display dialog msg with title "增强 Prompt" buttons {"取消", "删除密钥"} default button 1 cancel button 1 giving up after 45
    if gave up of reply then return ""
    return "DELETE"
end run
"""


def dialog(script, base):
    # Pass a strictly validated literal to osascript on stdin, never via argv.
    if not re.fullmatch(r"[a-zA-Z0-9.:/\[\]_-]{1,400}", base):
        raise ValueError("请检查地址。")
    try:
        proc = subprocess.run(
            ["/usr/bin/osascript", "-"],
            capture_output=True,
            check=False,
            timeout=50,
            input=script.replace("__TARGET__", base).encode("utf8"),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("未能打开或完成 macOS 密钥输入窗口。") from None
    if proc.returncode or not proc.stdout.strip():
        raise ValueError("已取消，密钥未更改。")
    return proc.stdout.decode("utf8").strip()


def enter_key(base):
    keychain(base, dialog(PROMPT, base))


def remove_key(base):
    if dialog(DELETE, base) != "DELETE":
        raise ValueError("已取消，密钥未更改。")
    keychain(base, delete=True)
