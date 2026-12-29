#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in defs flow whale; do uv run --quiet python ch38/$s.py > "$tmp/$s" & pids+=($!); done
for s in howmany catalog; do uv run --quiet python ch38/$s.py > "$tmp/$s"; done
for p in "${pids[@]}"; do wait "$p"; done
for s in defs flow whale howmany catalog; do echo "== $s.py"; cat "$tmp/$s"; done
for s in teeth guard; do echo "== $s.py"; uv run --quiet python ch38/$s.py; done
echo "== teeth.py --one"
if uv run --quiet python ch38/teeth.py --one 新舊兩版的標籤貼反; then echo "弄壞了卻沒有變紅"; exit 1; fi
echo "結束碼 1，CI 會擋下"
