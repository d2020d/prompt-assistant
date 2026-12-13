#!/bin/sh
set -eu
umask 077
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
PATH="$PATH:$HOME/.local/bin:/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin"
export PATH
if ! python3 -IB -c 'import sys, sqlite3; sys.exit(sys.version_info < (3,9))' 2>/dev/null; then
    echo 'Install Python 3.9+ with SQLite support first. 请先安装带 SQLite 的 Python 3.9 或更新版本。' >&2
    exit 1
fi
exec python3 -IB "$root/scripts/install.py" "$@"
