#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for m in curve headroom bounded; do
  uv run --quiet python -m "ch21.$m" > "$tmp/$m" 2>&1 & pids+=($!)
done
uv run --quiet python -m ch21.overload
rc=0
for p in "${pids[@]}"; do wait "$p" || rc=1; done
cat "$tmp/curve" "$tmp/headroom" "$tmp/bounded"
exit $rc
