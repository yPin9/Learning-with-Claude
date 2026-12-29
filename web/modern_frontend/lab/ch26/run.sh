#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch26
node tools/typecheck.ts ch26/app
node tools/typecheck.ts ch10/app ch26/app ch26/unreadable
node tools/typecheck.ts ch26/app ch26/keep
node ch26/mini-test.ts
node ch26/requests.ts
# 這兩支互不影響，一起跑省時間；輸出仍照順序印
out=$(mktemp); trap 'rm -f "$out"' EXIT
node ch26/board.ts > "$out" 2>&1 & board=$!
node ch26/optimistic.ts
rc=0; wait "$board" || rc=$?
cat "$out"; [ "$rc" = 0 ] || exit "$rc"
echo "-- 八個 overlay 疊在一起，13 條全部重跑"
node tools/typecheck.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch25/app ch26/app
node tools/repro.ts --overlay ch15/app --overlay ch16/app --overlay ch17/app --overlay ch18/app --overlay ch21/app --overlay ch22/app --overlay ch25/app --overlay ch26/app
