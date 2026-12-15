#!/usr/bin/env bash
# 付費：照 protocol.txt 跑完整批 trial（預設 10 輪 × 4 格 = 40 次 haiku，實測合計約 US$0.2）。check.sh 與 analyze.py 不會呼叫這支。
# 用法：bash run_eval.sh [起始輪 [結束輪]]      中途斷掉時從下一輪接著跑（已存在的編號 trial.sh 會拒絕覆蓋）
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
RUNS="${RUNS:-$AV_ROOT/lab/runs/practice-f}"; STOP_USD="${STOP_USD:-1.80}"
FROM="${1:-1}"; TO="${2:-10}"
spent() {  # 已凍結的 trial 的花費總和（試探的那次也算進去）
  cat "$RUNS"/*/meta.txt 2>/dev/null | sed -n 's/^total_cost_usd: //p' | awk '{s += $1} END {printf "%.4f", s}'
}
for i in $(seq "$FROM" "$TO"); do
  r=$(printf '%02d' "$i")
  for cell in "b1-allocate narrow" "b5-settle narrow" "b1-allocate selftest" "b5-settle selftest"; do
    set -- $cell; task="$1"; arm="$2"; label="${task%%-*}-$arm-t$r"
    [ -e "$RUNS/$label" ] && { echo "--- $label 已存在，跳過"; continue; }
    if awk -v s="$(spent)" -v m="$STOP_USD" 'BEGIN {exit !(s > m)}'; then
      echo "!!! 累計花費 US\$$(spent) 超過停止門檻 US\$$STOP_USD，照協定停止"; exit 4
    fi
    echo "=== $label $(date +%H:%M:%S)（累計 US\$$(spent)）"
    bash "$HERE/trial.sh" "$label" "$arm" "$task" || echo "!!! $label 腳本結束碼 $?（照協定記錄，不重跑）"
  done
done
echo "完成；累計 US\$$(spent)"
