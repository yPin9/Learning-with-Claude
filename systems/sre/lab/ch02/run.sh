#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch02.incidents
uv run --quiet python -m ch02.timeline
uv run --quiet python -m ch02.baseline
