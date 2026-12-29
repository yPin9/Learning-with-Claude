#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
b() { uv run --quiet python -m ch11.board "$@"; }
b old
b new 12:12
b new 12:19
b new 12:47
b new 12:12 --last 12:00
uv run --quiet python -m ch11.first_red
uv run --quiet python -m ch11.page "$tmp/board.html"
