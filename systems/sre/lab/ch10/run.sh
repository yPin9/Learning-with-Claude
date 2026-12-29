#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch10.follow
uv run --quiet python -m ch10.sampling
