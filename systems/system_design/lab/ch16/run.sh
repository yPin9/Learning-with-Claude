#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in models noisy proof; do uv run --quiet python -m ch16.$m; done
bash ch16/pg.sh
