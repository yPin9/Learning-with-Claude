#!/usr/bin/env bash
# Ch 40：重現本章每一段統計輸出。不呼叫任何 agent（付費實驗是 run_trials.sh / agent_trial.sh，凍結在 lab/runs/ch40/）。
# 全部是精確計算或固定 seed，每次輸出應該逐字相同。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE"
for s in estimators bias hetero coverage samplesize compare cluster; do
  echo "=================== stats_demo.py $s"
  python -B stats_demo.py "$s"
done
echo "=================== analyze_runs.py（讀 lab/runs/ch40/ 的凍結結果）"
python -B analyze_runs.py
echo "=================== probe_edges.py（把凍結的 agent.diff 套回中性副本，探測隱藏測試不測的輸入）"
python -B probe_edges.py
