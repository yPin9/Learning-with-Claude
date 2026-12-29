#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch09/broken.py > "$tmp/broken" & a=$!
uv run --quiet python ch09/table.py > "$tmp/table" & b=$!
for s in empty three uniform misread bound; do echo "== $s.py"; uv run --quiet python ch09/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in table broken; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== three.py --wrong（用標準差代替標準誤，應該變紅）"
if uv run --quiet python ch09/three.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
