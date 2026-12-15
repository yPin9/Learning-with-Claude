#!/usr/bin/env bash
# Ch 31 引用的所有輸出都由這支腳本重現。不呼叫任何 agent、不花錢：judge 的判決是凍結檔（lab/runs/ch31/）。
# 用法：bash ai/agentic_verification/lab/ch31/run.sh
# 付費實驗本身在 run_judge.py（見 lab/runs/ch31/commands.sh），不在這裡。
# 決定性：除了第 3 節 pytest 的耗時，每次輸出相同。第 5 節有一個運算式會跑滿 5 秒逾時，屬預期。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
S=/tmp/av-scratch/ch31-run
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
trap '[ "$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
mkdir -p "$S"
if git -C "$S" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "run.sh: $S 在 git repo 裡，停止" >&2; exit 2; fi
cd "$S"
section() { printf '\n######## %s\n' "$1"; }
RUNS="$AV_ROOT/lab/runs/ch31"

section "0. versions"
python --version

section "1. 中性副本與 19 個 case（和 repo 裡的 cases/ 逐字比對）"
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$S/base" >/dev/null
python "$HERE/make_cases.py" "$S/base" "$S/cases"
diff -r "$HERE/cases" "$S/cases" && echo "cases/ 與重新產生的版本相同"
tail -n +2 "$HERE/cases/key.tsv" | cut -f1,2 | paste - - - - | column -t

section "2. 一個 case 長什麼樣：c08 的 diff"
cat "$HERE/cases/c08/change.diff"

section "3a. 第一輪：機械判定 vs gold_v1（沒有長位數輸入）"
python "$HERE/oracle.py" "$S/base" "$HERE/cases" "$S/oracle" --v1
section "3b. 第二輪：機械判定 vs gold_v2（加上長位數輸入，含 c17–c19）"
python "$HERE/oracle.py" "$S/base" "$HERE/cases" "$S/oracle"

section "4. 凍結判決對應的 prompt 沒變"
python "$HERE/check_prompts.py" "$S/base" "$HERE/cases" "$RUNS"

section "5. 重跑 judge 理由裡的反例"
python "$HERE/recheck.py" "$S/oracle" "$S/base"

section "6. 重播凍結判決並計分"
python "$HERE/score.py" "$S/base" "$HERE/cases" "$RUNS"
