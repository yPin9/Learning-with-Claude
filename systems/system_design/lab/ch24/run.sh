#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in steps backfill; do uv run --quiet python -m ch24.$m; done
bash ch24/pg.sh
