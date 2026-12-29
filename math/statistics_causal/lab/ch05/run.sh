#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in se n_minus_1 strata; do uv run --quiet python ch05/$s.py > "$tmp/$s" & pids+=($!); done
for s in first_width lln size survey; do echo "== $s.py"; uv run --quiet python ch05/$s.py; done
bad=0; for p in "${pids[@]}"; do wait "$p" || bad=1; done
for s in se n_minus_1 strata; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== se.py --wrong（忘記開根號，應該變紅）"
if uv run --quiet python ch05/se.py --wrong > "$tmp/wrong"; then echo "檢查沒有牙齒"; exit 1; fi
tail -5 "$tmp/wrong"
exit $bad
