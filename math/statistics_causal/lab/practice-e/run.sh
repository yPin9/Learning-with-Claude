#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python practice-e/teeth.py > "$tmp/teeth" & t=$!
bad=0
for s in case quarrel payback reveal; do echo "== $s.py"; uv run --quiet python practice-e/$s.py || bad=1; done
echo "== check.py solution"; uv run --quiet python practice-e/check.py practice-e/solution || bad=1
wait $t || bad=1; echo "== teeth.py"; cat "$tmp/teeth"
echo "== check.py starter（空白模板，應該失敗）"
code=0; uv run --quiet python practice-e/check.py practice-e/starter > "$tmp/starter" || code=$?
tail -1 "$tmp/starter"
[ "$code" = 1 ] || { echo "空白模板應該回 1，得到 $code"; bad=1; }
echo "== check.py 不存在的資料夾"
code=0; uv run --quiet python practice-e/check.py practice-e/nowhere || code=$?
[ "$code" = 2 ] || { echo "讀不到檔案應該回 2，得到 $code"; bad=1; }
exit $bad
