#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
go() {   # 名稱 預期的結束碼 指令…；輸出先存起來，最後照順序印
  local name=$1 want=$2 rc=0; shift 2
  uv run --quiet python "$@" >"$T/$name" 2>&1 || rc=$?
  [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*" >>"$T/$name"; touch "$T/failed"; }
}
B=practice-b
go teeth 0 $B/teeth.py &
{ go v1 1 $B/harness.py $B/v1; go naive 1 $B/harness.py $B/naive; } &
{ go reference 0 $B/harness.py $B/reference; go half 1 $B/harness.py $B/reference --index-factor 0.5; go missing 2 $B/harness.py $B/沒有這個資料夾; } &
{ go compact 0 $B/harness.py $B/compact; go compact_half 0 $B/harness.py $B/compact --index-factor 0.5; go pricey 0 $B/harness.py $B/pricey; } &
wait
for n in v1 naive reference half compact compact_half pricey teeth missing; do echo "--- $n"; cat "$T/$n"; done
if [ -d $B/mine ]; then uv run --quiet python $B/harness.py $B/mine; fi
[ ! -e "$T/failed" ]
