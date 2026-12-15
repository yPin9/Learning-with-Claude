#!/usr/bin/env bash
# 練習 E 起始檔：所有付費／用額度的呼叫都寫在這裡，跑過一次就凍結，不放進任何會自動重跑的腳本。
# 用法：bash run_all.sh <工作資料夾>   （先填好 plan.tsv 與 rubric-addendum.md 再跑）
set -euo pipefail
source "${AV_TC:?先 source lab/env.sh}/../lab/env.sh"
WORK="$(cd "${1:?usage: run_all.sh <工作資料夾>}" && pwd -P)"
B="$AV_ROOT/lab/ch34/bench"
W=/tmp/av-scratch/practice-e            # scratch：一定要在任何 git repo 外
OUT="$WORK/runs"
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
mkdir -p "$W"
git -C "$W" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "scratch 在某個 git repo 裡" >&2; exit 2; }
bash "$AV_ROOT/lab/tools/home-diff.sh" mark
ls -la ~/.codex > "$W/codex-home-before.txt"   # home-diff.sh 不看 ~/.codex，另外比對

# 1. 基準：中性副本 → Ch 34 的 18 個 diff → 你的更難的 diff
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$W/neutral"
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench"
python -I -B "$WORK/make_hard.py" "$W/bench"
python -I -B "$AV_ROOT/lab/practice-e/harness/check_hard.py" "$W/bench"

# 2. 試跑（不計分）：codex 一次，確認格式與稽核
# TODO：python -I -B "$WORK/run_codex.py" "$W/bench" "$W/s-pilot" "$OUT/pilot-codex" d16 --k 1

# 3. 計分的 run：兩個 reviewer、plan.tsv 登錄的 diff 與 k
IDS="TODO"   # 例：d01 d02 ... d20
# TODO：python -I -B "$B/run_reviewer.py" "$W/bench" "$W/s-claude-haiku" "$OUT/claude-haiku" $IDS --k 2 --schema --cap 0.5 --per-call 0.2
# TODO：python -I -B "$WORK/run_codex.py" "$W/bench" "$W/s-codex" "$OUT/codex" $IDS --k 2

bash "$AV_ROOT/lab/tools/home-diff.sh" check || true
ls -la ~/.codex | diff "$W/codex-home-before.txt" - || true
# 凍結後：清掉輸出裡的帳號與家目錄路徑（參考 lab/tools/scrub-runs.py），再開始判定
