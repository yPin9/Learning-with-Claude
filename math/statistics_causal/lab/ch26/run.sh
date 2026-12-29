#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
bad=0
run() {  # 四個一批，照順序印
  local pids=() s
  for s in "$@"; do uv run --quiet python ch26/$s.py > "$tmp/$s" & pids+=($!); done
  for s in "${pids[@]}"; do wait "$s"; done
  for s in "$@"; do echo "== $s.py"; cat "$tmp/$s"; done
}
run grid conjugate twopromises priors
run ab peek mcmc
for s in conjugate mcmc; do
  echo "== $s.py --wrong"
  if uv run --quiet python ch26/$s.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
done
exit $bad
