#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py practice-a/measure.py 2026-02-13
py practice-a/measure.py 等審查 2026-02-02 2026-02-14 2026-02-13
want 2 py practice-a/measure.py 等審查 2026-02-02 2026-03-14 2026-02-13
py practice-a/measure.py 承恩看過 2026-02-23 2026-02-27 2026-02-26
want 0 py practice-a/check.py practice-a/solution
want 1 py practice-a/check.py practice-a/blank
want 1 py practice-a/check.py practice-a/broken
want 2 py practice-a/check.py practice-a/no-such-folder
py practice-a/mutate.py
