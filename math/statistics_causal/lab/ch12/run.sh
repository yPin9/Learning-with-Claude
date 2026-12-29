#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch12/aa.py > "$tmp/aa" & a=$!
uv run --quiet python ch12/bias.py > "$tmp/bias" & b=$!
for s in two prop delta split linear denom relative small; do echo "== $s.py"; uv run --quiet python ch12/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in aa bias; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== delta.py --wrong（忘記分母也在晃，應該變紅）"
if uv run --quiet python ch12/delta.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
