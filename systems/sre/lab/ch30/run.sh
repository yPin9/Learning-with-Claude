#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch30.audit
uv run --quiet python -m ch30.config_guard
uv run --quiet python -m ch30.flags
