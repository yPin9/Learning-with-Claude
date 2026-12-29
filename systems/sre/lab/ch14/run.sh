#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch14.load
uv run --quiet python -m ch14.roster
uv run --quiet python -m ch14.handoff
