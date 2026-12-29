#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch32
node ch32/types.ts
echo "-- Flight 與大小"
node ch32/look.ts
echo "-- 換日期"
node ch32/state.ts
echo "-- 能傳什麼"
node ch32/props.ts
echo "-- 邊界"
node ch32/boundary.ts
node ch32/boundary.ts --dev
