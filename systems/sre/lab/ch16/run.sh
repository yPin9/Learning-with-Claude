#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch16.suspects
uv run --quiet python -m ch16.locate
uv run --quiet python -m ch16.locate --quiz 5
uv run --quiet python -m ch16.locate --quiz 6
uv run --quiet python -m ch16.safe_delete
uv run --quiet python -m ch16.options
