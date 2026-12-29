#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in keys moves hotrow; do uv run --quiet python -m ch15.$m; done
bash ch15/pg.sh
