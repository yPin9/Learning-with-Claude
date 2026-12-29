#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch40/spread.py > "$tmp/spread" & p=$!
for s in ways single fan words teeth; do echo "== $s.py"; uv run --quiet python ch40/$s.py; done
wait $p; echo "== spread.py"; cat "$tmp/spread"
echo "== say.py（前四封沒過是預期的，所以結束碼要是 1）"
rc=0; uv run --quiet python ch40/say.py || rc=$?
[ "$rc" = 1 ] || { echo "say.py 的結束碼是 ${rc}，應該是 1"; exit 1; }
rc=0; uv run --quiet python ch40/say.py "$tmp/none.md" || rc=$?
[ "$rc" = 2 ] || { echo "找不到檔案時的結束碼是 ${rc}，應該是 2"; exit 1; }
