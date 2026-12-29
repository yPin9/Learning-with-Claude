#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python practice-b/teeth.py > "$tmp/teeth" & t=$!
bad=0
uv run --quiet python practice-b/tour.py || bad=1
wait $t || bad=1
echo "== teeth.py"; cat "$tmp/teeth"; exit $bad
