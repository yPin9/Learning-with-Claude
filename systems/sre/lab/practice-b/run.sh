#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { PYTHONDONTWRITEBYTECODE=1 uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
want 0 py practice-b/score.py practice-b/solution
want 1 py practice-b/score.py practice-b/blank
want 1 py practice-b/score.py practice-b/broken
want 2 py practice-b/score.py practice-b/no-such-folder
py practice-b/mutate.py
bash tools/need-prom.sh || exit $?          # 沒有 promtool：前面照常印，最後以 77 結束（轉檔這一段沒有測）
want 0 py practice-b/export.py practice-b/solution
want 1 py practice-b/export.py practice-b/broken
