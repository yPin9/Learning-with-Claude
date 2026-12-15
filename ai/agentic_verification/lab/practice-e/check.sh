#!/usr/bin/env bash
# 練習 E 驗收：bash check.sh <你的工作資料夾> [凍結輸出資料夾，預設 <工作資料夾>/runs]
# 工作資料夾裡要有：plan.tsv、rubric-addendum.md、make_hard.py、verdicts.tsv、claims.py、results.tsv、perdiff.tsv、misses.tsv
# （起始檔見 lab/practice-e/start/，參考解答見 lab/practice-e/solution/，它的凍結輸出在 lab/runs/practice-e/）。
# 核心 K1–K8 全部達成才算過關，結束碼 0；延伸 X1–X3 只列結果。每一項獨立判定，起始檔也能跑完並列出還沒達成的項目。
# 不呼叫任何 agent、不用網路。基準在 mktemp 的暫存資料夾（repo 外）重建：中性副本 → Ch 34 make_bench.py → 你的 make_hard.py。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
: "${AV_TC:?先 source lab/env.sh}"
export AV_ROOT="$(cd "$LAB/.." && pwd)"   # make_hard.py、claims.py 用它找 lab/
WORK="$(cd "${1:?usage: check.sh <工作資料夾> [凍結輸出資料夾]}" && pwd -P)" || exit 2
RUNS="${2:-$WORK/runs}"
[ -d "$RUNS" ] && RUNS="$(cd "$RUNS" && pwd -P)"
W="$(mktemp -d)"; W="$(cd "$W" && pwd -P)"
trap 'cd / && rm -rf "$W"' EXIT
export PYTHONDONTWRITEBYTECODE=1

echo "== 0. 重建基準（有規格與沒規格各一份），套上你的 make_hard.py"
bash "$LAB/tools/agent-copy.sh" "$W/neutral" >/dev/null
for c in spec nospec; do
  flag=""; [ $c = nospec ] && flag="--no-spec"
  python -I -B "$LAB/ch34/bench/make_bench.py" "$W/neutral" "$W/bench-$c" $flag >/dev/null || { echo "make_bench 失敗" >&2; exit 2; }
  if [ -f "$WORK/make_hard.py" ]; then
    python -I -B "$WORK/make_hard.py" "$W/bench-$c" 2>&1 | tail -3 | sed "s/^/   [$c] /"
  else
    echo "   [$c] 找不到 make_hard.py"
  fi
done
echo "== 1. 更難的 diff（harness/check_hard.py，有規格的基準）"
python -I -B "$HERE/harness/check_hard.py" "$W/bench-spec" 2>&1 | sed 's/^/   /'
hard_rc=${PIPESTATUS[0]}
echo "== 2. 驗收項目"
python -I -B "$HERE/harness/check_work.py" "$WORK" "$RUNS" "$W/bench-spec" "$W/bench-nospec" "$hard_rc"
