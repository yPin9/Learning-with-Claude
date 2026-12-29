#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch34
echo "-- 五種送法"
node ch34/compare.ts
echo "-- 攤平會撞到什麼"
node ch34/edge.ts
echo "-- 開發時與打包後"
node ch34/dev.ts
echo "-- 外掛"
node ch34/plugin.ts
