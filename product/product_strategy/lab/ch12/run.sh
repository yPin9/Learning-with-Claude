#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for f in repackage fences bundle; do uv run --quiet --locked python "ch12/$f.py"; done
