#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch29.check
uv run --quiet python -m ch29.canary
uv run --quiet python -m ch29.rollback
