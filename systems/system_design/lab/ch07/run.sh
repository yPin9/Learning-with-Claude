#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in bottleneck usl headroom; do uv run --quiet python -m ch07.$m; done
