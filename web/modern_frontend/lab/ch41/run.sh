#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
S="ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch25/app"
OUT=$(mktemp)
trap 'rm -f "$OUT"' EXIT
node node_modules/typescript/bin/tsc -p ch41
node ch41/npm.ts > "$OUT" & # 不用瀏覽器，和其他項目同時跑，最後才印
NPM=$!
node tools/typecheck.ts $S ch40/app ch41/app ch41/worker
node ch41/exercise.ts
node ch41/doors.ts
node ch41/matrix.ts
node ch41/board.ts
node ch41/html.ts
node ch41/token.ts
node ch41/third.ts
node ch41/leak.ts
wait $NPM
cat "$OUT"
echo "-- 疊上 ch40 與 ch41，13 條全部重跑"
S="$S ch40/app ch41/app ch41/worker"
node tools/repro.ts ${S//ch/--overlay ch}
