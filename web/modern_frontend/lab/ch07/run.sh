#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch06/lens.ts ch07
echo "-- guards.ts"; node ch07/guards.ts
echo "-- lost.ts"; node ch07/lost.ts
echo "-- flags.ts"; node ch07/flags.ts
echo "-- state.ts"; node ch07/state.ts
echo "-- add-state.ts"; node ch07/add-state.ts
