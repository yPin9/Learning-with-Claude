#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch45.capacity
uv run --quiet python -m ch45.rights
