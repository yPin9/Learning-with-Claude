#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { echo "== $*"; uv run --quiet python "$@"; }
bad=0
uv run --quiet python practice-d/teeth.py > "$tmp/t" 2>&1 & t=$!
py practice-d/sheet.py || bad=1
py practice-d/check.py practice-d/solution || bad=1
py practice-d/lists.py || bad=1
py practice-d/answers.py || bad=1
py practice-d/blind.py || bad=1
if py practice-d/check.py practice-d/starter; then echo "空白起始檔竟然過了"; bad=1; fi
rc=0; py practice-d/check.py practice-d/nothing || rc=$?
[ "$rc" = 2 ] || { echo "沒有檔案時，結束碼應該是 2，現在是 $rc"; bad=1; }
wait $t || bad=1
echo "== teeth.py"; cat "$tmp/t"; exit $bad
