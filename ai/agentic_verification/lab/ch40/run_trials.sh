#!/usr/bin/env bash
# 付費：依 protocol.txt 跑 n 次 trial（預設 10 次、claude-haiku-5-5、b2-parse-amount）。run.sh 不會呼叫這支。
# 用法：bash run_trials.sh [n] [model] [task]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
N="${1:-10}"; MODEL="${2:-claude-haiku-5-5}"; TASK="${3:-b2-parse-amount}"
for i in $(seq -w 1 "$N"); do
  label="${TASK%%-*}-$(echo "$MODEL" | sed 's/^claude-//; s/-[0-9-]*$//')-t$i"
  echo "=== $label $(date +%H:%M:%S)"
  bash "$HERE/agent_trial.sh" "$label" "$MODEL" "$TASK" || echo "!!! $label 腳本結束碼 $?（照協定記錄，不重跑）"
done
