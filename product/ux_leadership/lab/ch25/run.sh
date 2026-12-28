#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for part in ladder monte tornado ask; do
  uv run --quiet python ch25/roi.py "$part"
  echo
done
