#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { PYTHONDONTWRITEBYTECODE=1 uv run --quiet python "$@"; }
expect() { [ "$1" -eq "$2" ] || { echo "結束碼應該是 ${2}，得到 ${1}" >&2; exit 1; }; }
for x in items days crowd; do py final/brief.py "$x"; done
py final/brief.py weeks final/solution
rc=0; py final/evaluate.py final/solution final/another final/hollow final/broken > "$tmp/out" || rc=$?
cat "$tmp/out"; expect "$rc" 1
for x in solution another hollow; do grep -q "^final/${x}：PASS" "$tmp/out" || { echo "${x} 應該通過" >&2; exit 1; }; done
rc=0; py final/evaluate.py final/starter || rc=$?; expect "$rc" 1
rc=0; py final/evaluate.py final/no-such-folder || rc=$?; expect "$rc" 2
py final/teeth.py
