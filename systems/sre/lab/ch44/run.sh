#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch44.quality_sli
uv run --quiet python -m ch44.degrade
