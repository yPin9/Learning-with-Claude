#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in little curves variation bounded burst; do uv run --quiet python -m ch06.$m; done
