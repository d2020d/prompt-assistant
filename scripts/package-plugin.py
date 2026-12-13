"""Produce a deterministic ZIP with an explicit file list and SHA-256 checksum."""

import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from install import ROOT, RUNTIME, VERSION

DOCS = (
    "README.md",
    "README_zh.md",
    "LICENSE",
    "CHANGELOG.md",
    "PRIVACY.md",
    "SECURITY.md",
    "docs/rewrite.png",
    "docs/library.png",
    "docs/demo.gif",
)
OUT = ROOT / "dist"
OUT.mkdir(exist_ok=True)
target = OUT / f"prompt-assistant-{VERSION}.zip"
files = sorted(RUNTIME + [Path(name) for name in DOCS])
for rel in files:
    source = ROOT / rel
    if not source.is_file() or source.resolve() != source:
        raise SystemExit(f"Missing or linked file: {rel}")
with ZipFile(target.with_suffix(".tmp"), "w") as archive:
    for rel in files:
        entry = ZipInfo(f"prompt-assistant/{rel.as_posix()}", (2026, 1, 1, 0, 0, 0))
        entry.create_system = 3
        mode = 0o100755 if rel.name in ("install.sh", "start") else 0o100644
        entry.external_attr = mode << 16
        archive.writestr(entry, (ROOT / rel).read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
target.with_suffix(".tmp").replace(target)
digest = hashlib.sha256(target.read_bytes()).hexdigest()
OUT.joinpath(target.name + ".sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
print(target)
