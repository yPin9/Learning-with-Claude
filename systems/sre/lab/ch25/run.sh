#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in bucket tenants priority early waiting_room; do
  uv run --quiet python -m "ch25.$m"
done
