#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python -m ch22.pick > "$tmp/pick" 2>&1 & p1=$!
uv run --quiet python -m ch22.propagate > "$tmp/prop" 2>&1 & p2=$!
uv run --quiet python -m ch22.slow_payment > "$tmp/slow" 2>&1 & p3=$!
rc=0
uv run --quiet python -m ch22.budget || rc=1
uv run --quiet python -m ch22.trickle || rc=1
for p in $p1 $p2 $p3; do wait "$p" || rc=1; done
cat "$tmp/pick" "$tmp/slow" "$tmp/prop"
exit $rc
