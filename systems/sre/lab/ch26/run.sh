#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=(); rc=0
for m in omission client_limit knee shape; do      # 四支大多在等，平行跑約 20 秒
  uv run --quiet python -m "ch26.$m" > "$tmp/$m" 2>&1 & pids+=($!)
done
for p in "${pids[@]}"; do wait "$p" || rc=1; done
cat "$tmp/omission" "$tmp/client_limit" "$tmp/knee" "$tmp/shape"
exit $rc
