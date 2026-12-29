#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch14/bias.py > "$tmp/bias" & a=$!
for s in theta compare missing ratio; do echo "== $s.py"; uv run --quiet python ch14/$s.py; done
wait $a; echo "== bias.py"; cat "$tmp/bias"
