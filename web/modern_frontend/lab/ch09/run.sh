#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch06/lens.ts ch09
echo "-- cost.ts"; node ch09/cost.ts
