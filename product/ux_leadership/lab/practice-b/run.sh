#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/practice-b"; cp -R practice-b/starter "$T/practice-b/mine"; cp -R ch14/public "$T/practice-b/mine/public"
# 四件事互不相干，同時跑，再照順序印出來
node practice-b/check.mjs "$T/practice-b/mine" >"$T/1" 2>&1 & A=$!
node practice-b/check.mjs practice-b/solution >"$T/2" 2>&1 & B=$!
node practice-b/check.mjs practice-b/solution --api >"$T/3" 2>&1 & C=$!
node practice-b/placement.mjs >"$T/4" 2>&1 & D=$!
a=0; wait $A || a=$?; b=0; wait $B || b=$?; c=0; wait $C || c=$?; d=0; wait $D || d=$?
echo "== 還沒動手的起點要失敗"; sed "s|$T/||" "$T/1"
echo "== 參考解答：只有原本的 app"; cat "$T/2"
echo "== 參考解答：後端有 /api/slots"; cat "$T/3"
echo "== 選項放哪裡、規則抄本對不對"; cat "$T/4"
[ "$a" -eq 1 ] || { echo "起點應該要失敗，結果是 $a"; exit 1; }
[ "$b$c$d" = 000 ] || { echo "參考解答應該要通過：$b $c $d"; exit 1; }
echo "== 牙齒測試：參考解答每次只弄壞一處"; node practice-b/teeth.mjs
echo "== 共用工具"; node ch11/lint_flow.mjs practice-b/solution/flow.json; node ch37/facts.mjs --public practice-b/solution/public
