#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in drift tamper curve; do uv run --quiet python ch39/$s.py > "$tmp/$s" & pids+=($!); done
echo "== pipe.py build"; uv run --quiet python ch39/pipe.py build "$tmp/card"
echo "== pipe.py verify"; uv run --quiet python ch39/pipe.py verify "$tmp/card"
echo "== seed.py"; uv run --quiet python ch39/seed.py
for p in "${pids[@]}"; do wait "$p"; done
for s in drift tamper curve; do echo "== $s.py"; cat "$tmp/$s"; done
