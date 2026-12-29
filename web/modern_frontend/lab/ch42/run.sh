#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
S="ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch25/app"
node node_modules/typescript/bin/tsc -p ch42
node tools/typecheck.ts ch42/app
node tools/typecheck.ts $S ch40/app ch41/app ch41/worker ch42/app ch42/sw
node ch42/sources.ts
node ch42/vlq.ts
node ch42/pipeline.ts
node ch42/group.ts
node ch42/noise.ts
node ch42/scrub.ts
node ch42/volume.ts
node ch42/exercise.ts
echo "-- 疊上 ch40、ch41、ch42，13 條全部重跑"
S="$S ch40/app ch41/app ch41/worker ch42/app ch42/sw"
node tools/repro.ts ${S//ch/--overlay ch}
