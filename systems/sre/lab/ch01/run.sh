#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch01.two_reports
uv run --quiet python -m ch01.where_it_breaks
uv run --quiet python -m ch01.replay
