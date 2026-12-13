"""SQLite schema v1 is also used by the original web panel."""

import os
import re
import sqlite3
import sys
import time
import unicodedata
import uuid
from contextlib import closing
from pathlib import Path

SLOT = re.compile(r"\{\{([^{}\r\n]+)\}\}")
COLUMNS = "id,name,tags,body,pinned,revision,last_used AS lastUsed"
STALE = "模板已更新或删除，请重新打开。"


def location():
    if sys.platform == "darwin":
        folder = Path.home() / "Library/Application Support/Codex Prompt Enhancer"
    else:
        folder = Path.home() / ".local/share/prompt-assistant"
    return folder / "prompt-library.sqlite3"


def key(value):
    return unicodedata.normalize("NFKC", value.strip()).casefold()


def check(value, limit, optional=False):
    if (
        not isinstance(value, str)
        or "\0" in value
        or len(value) > limit
        or (not optional and not value.strip())
    ):
        raise ValueError("请检查输入内容，最多 %d 个字符。" % limit)
    return value


def slots(body):
    return list(dict.fromkeys(v.strip() for v in SLOT.findall(body) if v.strip()))


def prepare(db):
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        db.execute("""CREATE TABLE prompts (
            id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL,
            name_key TEXT NOT NULL UNIQUE, tags TEXT NOT NULL, body TEXT NOT NULL,
            pinned INTEGER NOT NULL DEFAULT 0, last_used INTEGER NOT NULL DEFAULT 0,
            updated INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 1)""")
        db.execute("PRAGMA user_version = 1")
    elif version != 1:
        raise ValueError("提示词库版本不兼容，未作修改。")


def run(action, data, path=None):
    path = path or location()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists():
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.row_factory = sqlite3.Row
        prepare(db)
        return perform(db, action, data)


def perform(db, action, data):
    if action in ("list", "search"):
        query = key(check(data.get("query", ""), 200, True))
        results = []
        for row in db.execute(
            f"""SELECT {COLUMNS} FROM prompts
                ORDER BY name_key=? DESC, pinned DESC,last_used DESC,updated DESC,name_key""",
            (query,),
        ):
            entry = dict(row)
            entry["pinned"] = bool(entry["pinned"])
            if action == "search":
                if not any(query in key(entry[k]) for k in ("name", "tags")):
                    continue
                variables = slots(entry.pop("body"))
                results.append(dict(entry, variables=variables))
                if len(results) == 20:
                    break
            else:
                results.append(dict(entry=entry, variables=slots(entry["body"])))
        return {"items": results}

    now = int(time.time() * 1000)
    current = None
    if action != "save" or "id" in data or "revision" in data:
        version = (str(uuid.UUID(check(data.get("id"), 36))).upper(), data.get("revision"))
        if type(version[1]) is not int or version[1] < 1:
            raise ValueError(STALE)
        current = db.execute(
            f"SELECT {COLUMNS} FROM prompts WHERE id=? AND revision=?", version
        ).fetchone()
        if not current:
            raise ValueError(STALE)
    if action == "delete":
        db.execute("DELETE FROM prompts WHERE id=? AND revision=?", version)
    elif action in ("render", "preview"):
        values = data.get("values", {})
        if not isinstance(values, dict):
            raise ValueError("请检查变量。")
        body = current["body"]
        missing = [v for v in slots(body) if not check(values.get(v, ""), 4000, True).strip()]
        if missing:
            return {"missing": missing}

        def replace(match):
            name = match[1].strip()
            return values[name] if name else match[0]

        text = check(SLOT.sub(replace, body), 4000)
        if action == "render":
            db.execute("UPDATE prompts SET last_used=? WHERE id=? AND revision=?", (now, *version))
        return {"missing": [], "text": text}
    elif action == "replaceBody":
        db.execute(
            "UPDATE prompts SET body=?,updated=?,revision=revision+1 WHERE id=? AND revision=?",
            (check(data.get("body"), 4000), now, *version),
        )
    elif action == "save":
        name = check(data.get("name"), 80).strip()
        tags = check(data.get("tags", ""), 200, True).strip()
        body = check(data.get("body"), 4000)
        pinned = data.get("pinned", False)
        if type(pinned) is not bool:
            raise ValueError("请检查置顶选项。")
        fields = (name, key(name), tags, body, pinned, now)
        duplicate = db.execute(
            f"SELECT {COLUMNS} FROM prompts WHERE name_key=?", (key(name),)
        ).fetchone()
        if duplicate and (not current or current["id"] != duplicate["id"]):
            return {"conflict": dict(duplicate)}
        if current:
            db.execute(
                """UPDATE prompts SET name=?,name_key=?,tags=?,body=?,pinned=?,updated=?,
                revision=revision+1 WHERE id=? AND revision=?""",
                (*fields, *version),
            )
        else:
            db.execute(
                "INSERT INTO prompts(name,name_key,tags,body,pinned,updated,id) VALUES(?,?,?,?,?,?,?)",
                (*fields, str(uuid.uuid4()).upper()),
            )
    else:
        raise ValueError("未知模板操作。")
    return {"ok": True}
