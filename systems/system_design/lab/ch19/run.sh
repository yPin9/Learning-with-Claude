#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in who_breaks parse compat sunset; do uv run --quiet python -m ch19.$m; done
