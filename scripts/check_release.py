"""Check public paths, staged bytes, archive contents and checksums without a network connection."""

import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
from zipfile import ZipFile

from install import ROOT, RUNTIME, VERSION

DOCUMENTS = {
    "README.md",
    "README_zh.md",
    "LICENSE",
    "CHANGELOG.md",
    "PRIVACY.md",
    "SECURITY.md",
    "docs/rewrite.png",
    "docs/library.png",
    "docs/demo.gif",
}
EXPECTED = {str(path) for path in RUNTIME} | DOCUMENTS
DEVELOPMENT = {
    ".github/ISSUE_TEMPLATE/bug.md",
    ".github/ISSUE_TEMPLATE/feature.md",
    ".github/workflows/check.yml",
    ".gitignore",
    ".gitattributes",
    "CONTRIBUTING.md",
    "pyproject.toml",
    "tests/check_codex.py",
    "tests/panel.cjs",
    "tests/test_prompt_plugin.py",
    "scripts/package-plugin.py",
    "scripts/check_release.py",
}
LOCAL = re.compile(
    rb"(?:/(?:Users|home|Volumes)/[^\s/]+/|[A-Za-z]:\\Users\\|https?://[^/\s]+:[^/\s]+@)"
)
PRIVATE = re.compile(
    rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{24,}"
)
LINK = re.compile(r"\]\(([^)# ]+)(?:#[^)]*)?\)")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check():
    tag = os.environ.get("GITHUB_REF", "")
    if tag.startswith("refs/tags/"):
        require(tag == f"refs/tags/v{VERSION}", "Release tag differs from the plugin version")
    paths = set(git("ls-files", "-z").decode().strip("\0").split("\0"))
    require(
        paths == EXPECTED | DEVELOPMENT,
        f"Review public file list differences: {paths ^ (EXPECTED | DEVELOPMENT)}",
    )
    for name in sorted(paths):
        file = ROOT / name
        require(file.resolve() == file and file.is_file(), f"Missing or linked file: {name}")
        data = file.read_bytes()
        require(git("show", ":" + name) == data, f"Unstaged difference: {name}")
        require(
            not (LOCAL.search(data) or PRIVATE.search(data)),
            f"Review local path or credential in {name}",
        )
        if name.endswith(".md"):
            if name in ("README.md", "README_zh.md"):
                asset = f"/releases/download/v{VERSION}/prompt-assistant-{VERSION}.zip"
                for suffix in ("", ".sha256"):
                    require(asset + suffix + ")" in data.decode(), f"Stale download link: {name}")
            for ref in LINK.findall(data.decode()):
                if "://" not in ref:
                    rel = (file.parent / ref).resolve().relative_to(ROOT).as_posix()
                    require(rel in (EXPECTED if name in EXPECTED else paths), f"Broken link: {ref}")
    package = ROOT / "dist" / f"prompt-assistant-{VERSION}.zip"
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    require(
        Path(str(package) + ".sha256").read_text().strip() == f"{digest}  {package.name}",
        "Checksum mismatch",
    )
    with ZipFile(package) as z:
        require(z.testzip() is None, "Corrupt ZIP")
        require(
            sorted(z.namelist()) == sorted("prompt-assistant/" + n for n in EXPECTED),
            "Unexpected archive entries",
        )
        for entry in z.infolist():
            rel = entry.filename.split("/", 1)[1]
            mode = entry.external_attr >> 16
            require(
                stat.S_ISREG(mode) and z.read(entry) == (ROOT / rel).read_bytes(),
                f"Archive mismatch: {rel}",
            )
            if rel.endswith(("/start", "install.sh")):
                require(
                    mode & stat.S_IXUSR and os.access(ROOT / rel, os.X_OK),
                    f"Missing execute bit: {rel}",
                )
    print(
        f"PASS • {len(paths)} tracked files, {len(EXPECTED)} distribution files, local links, modes and SHA-256"
    )


if __name__ == "__main__":
    check()
