#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { echo "== $*"; uv run --quiet python "$@"; }
bad=0
py practice-c/reports.py > "$tmp/a" 2>&1 & a=$!
py practice-c/check.py practice-c/solution || bad=1
wait $a || bad=1
uv run --quiet python practice-c/teeth.py > "$tmp/t" 2>&1 & t=$!
py practice-c/answers.py > "$tmp/b" 2>&1 || bad=1
py practice-c/blind.py >> "$tmp/b" 2>&1 || bad=1
if py practice-c/check.py practice-c/starter >> "$tmp/b" 2>&1; then echo "空白起始檔竟然過了"; bad=1; fi
rc=0; py practice-c/check.py practice-c/nothing >> "$tmp/b" 2>&1 || rc=$?
[ "$rc" = 2 ] || { echo "沒有檔案時，結束碼應該是 2，現在是 $rc"; bad=1; }
wait $t || bad=1
cat "$tmp/a" "$tmp/b"; echo "== teeth.py"; cat "$tmp/t"; exit $bad
