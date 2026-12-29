#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in design burn se; do uv run --quiet python ch17/$s.py > "$tmp/$s" & pids+=($!); done
for s in user carry toy when analyze; do echo "== $s.py"; uv run --quiet python ch17/$s.py; done
for p in "${pids[@]}"; do wait "$p"; done
for s in design burn se; do echo "== $s.py"; cat "$tmp/$s"; done
