#!/usr/bin/env bash
# 練習 F 驗收：bash check.sh <工作資料夾>（裡面有 protocol.txt、results.json、notes.txt；results.json 的 runs_dir 指向凍結的 trial）
# 核心 12 項全部達成才算過關，結束碼 0；延伸項（X）只列結果。不呼叫 agent、不用網路。
# 會對每份 agent.diff 重跑 grade.py、對每份 transcript 重跑 rules.py：40 次 trial 約 1–2 分鐘（視負載）。起始檔也能跑完，列出未達成項目。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${AV_TC:?先 source lab/env.sh}"
DIR="$(cd "${1:?usage: check.sh <工作資料夾>}" && pwd -P)" || exit 2
export PYTHONDONTWRITEBYTECODE=1
python -B "$HERE/check.py" "$DIR"
