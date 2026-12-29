#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --quiet python ch35/broken.py > "$tmp/broken" & a=$!
bad=0
for s in weights placebo many offset; do echo "== $s.py"; uv run --quiet python ch35/$s.py; done
wait $a || bad=1; echo "== broken.py"; cat "$tmp/broken"
echo "== weights.py --wrong（搬成負的也不管，核對應該變紅）"
out=$(uv run --quiet python ch35/weights.py --wrong | grep "手寫版"); echo "$out"
if grep -q "一致" <<< "$out"; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
