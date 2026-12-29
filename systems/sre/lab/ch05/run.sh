#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch05.try_targets
uv run --quiet python -m ch05.window
uv run --quiet python -m ch05.contract
uv run --quiet python -m ch05.latency
uv run --quiet python -m ch05.low_traffic
