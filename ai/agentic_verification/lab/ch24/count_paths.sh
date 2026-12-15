#!/usr/bin/env bash
# Ch 24 §路徑爆炸：用 crosshair -v 的除錯輸出數「走了幾條路徑」。由 run.sh 第 5b 段呼叫。
set -u
cd "$(dirname "$0")"
for n in 8 12; do
  ln=$(grep -n "def tally$n" explode.py | cut -d: -f1)
  log="${OUT:-/tmp/av-scratch/ch24/out}/tally${n}_v.log"
  crosshair check -v --report_all --per_condition_timeout 30 "explode.py:$ln" >"$log" 2>&1
  iters=$(grep -c "__iter__() Iteration" "$log")
  last=$(grep "Path tree stats" "$log" | tail -1 | sed 's/.*Path tree stats //')
  verdict=$(grep -E "(error|info):" "$log" | grep -v "^ " | tail -1 | sed 's/.*explode.py:[0-9]*: //' | cut -c1-60)
  echo "tally$n：路徑 $((2 ** n)) 條，走了 $iters 條；最後的路徑樹統計 $last；結果 $verdict"
done
