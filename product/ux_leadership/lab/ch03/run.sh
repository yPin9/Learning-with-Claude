#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch03/coverage.py
uv run --quiet python ch03/where_not_why.py
node ch03/same_code.mjs
uv run --quiet python ch03/worth_it.py
