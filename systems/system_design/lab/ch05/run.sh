#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch05.tail
uv run --quiet python -m ch05.omission
uv run --quiet python -m ch05.hedge
uv run --quiet python -m ch05.budget
