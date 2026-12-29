#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in library wait; do uv run --quiet python ch19/$s.py > "$tmp/$s" & pids+=($!); done
for s in weekly index leak holdout; do echo "== $s.py"; uv run --quiet python ch19/$s.py; done
for p in "${pids[@]}"; do wait "$p"; done
for s in library wait; do echo "== $s.py"; cat "$tmp/$s"; done
