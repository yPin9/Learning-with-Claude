#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch13/design.py > "$tmp/design" & a=$!
uv run --quiet python ch13/balance.py > "$tmp/balance" & b=$!
for s in six shuffle conservative itt who; do echo "== $s.py"; uv run --quiet python ch13/$s.py; done
wait $a; echo "== design.py"; cat "$tmp/design"
wait $b; echo "== balance.py"; cat "$tmp/balance"
