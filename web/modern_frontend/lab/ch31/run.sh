#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch31
node ch31/first.ts
echo "-- 時間線"
node ch31/timeline.ts
echo "-- 不一致"
node ch31/mismatch.ts production
node ch31/mismatch.ts development
echo "-- 內嵌資料"
node ch31/inject.ts
echo "-- 早到的操作"
node ch31/replay.ts
node ch31/selective.ts
echo "-- 伺服器端的失敗"
node ch31/failures.ts
