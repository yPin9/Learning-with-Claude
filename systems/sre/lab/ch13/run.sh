#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in audit what_if route lint; do uv run --quiet python -m "ch13.$m"; done
