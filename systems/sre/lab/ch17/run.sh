#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch17.gaps
uv run --quiet python -m ch17.lint_updates
uv run --quiet python -m ch17.monthly
