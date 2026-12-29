#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { PYTHONDONTWRITEBYTECODE=1 uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
want 0 py practice-a/check.py practice-a/solution
want 1 py practice-a/check.py practice-a/blank
want 1 py practice-a/check.py practice-a/broken
want 2 py practice-a/check.py practice-a/no-such-folder
py practice-a/mutate.py
