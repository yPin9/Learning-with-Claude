#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
uv run --quiet --locked python ch10/bootstrap.py > "$D/b" & P=$!       # 最慢的一支先在背景跑
for f in psm demand; do uv run --quiet --locked python "ch10/$f.py"; done
wait "$P" || { cat "$D/b"; exit 1; }
cat "$D/b"
