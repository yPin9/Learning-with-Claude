#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in real always compare; do uv run --quiet python ch15/$s.py > "$tmp/$s" & pids+=($!); done
for s in daily walk bounds spend stop; do echo "== $s.py"; uv run --quiet python ch15/$s.py; done
for p in "${pids[@]}"; do wait "$p"; done
for s in always compare real; do echo "== $s.py"; cat "$tmp/$s"; done
