#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in dual race compare downtime; do uv run --quiet python -m ch26.$m; done
bash ch26/pg.sh
