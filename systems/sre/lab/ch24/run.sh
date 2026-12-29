#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch24.bulkhead
uv run --quiet python -m ch24.breaker
uv run --quiet python -m ch24.shards
