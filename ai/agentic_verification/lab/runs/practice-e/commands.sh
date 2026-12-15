#!/usr/bin/env bash
# 練習 E 參考解答的 agent 呼叫（2026-12-10 實際執行，輸出凍結在本資料夾）。會花錢／用額度，不在 lab/practice-e/run.sh 裡。
# 重跑的結果會和凍結的版本不同。全部在 repo 外的 /tmp/av-scratch/practice-e 進行；每次呼叫一個全新的 scratch repo。
# 預先登錄：lab/practice-e/solution/plan.tsv（registered_utc 早於下面每一個計分 run 的 start_utc）。
#   pilot-codex/           codex 試跑 1 次（d16，不計分），確認 --output-schema、JSONL 稽核、~/.codex 的寫入
#   claude-haiku/ codex/   d01–d20 各 2 次（有規格的基準 + make_hard.py 的 d19、d20）
#   claude-haiku-nospec/ codex-nospec/   --no-spec 基準上的 d19、d20 各 2 次
#   claude-opus/           對照：d19、d20 各 2 次
# 實際執行紀錄：第一次啟動時 zsh 沒有拆開 $ALL（把 20 個 id 當成一個參數），mkrepo 失敗、沒有送出任何呼叫，清掉重跑；
# codex-nospec 第一次因 run_codex.py 讀不到 AV_ROOT（env.sh 沒有 export 它）在呼叫前就中止，改讀 AV_TC 後重跑。
# claude 的花費與實際回覆模型在各資料夾的 meta.tsv；codex 的 token 數在 usage.tsv（ChatGPT 登入，沒有美元金額）。
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/env.sh"
B="$AV_ROOT/lab/ch34/bench"
S="$AV_ROOT/lab/practice-e/solution"
W=/tmp/av-scratch/practice-e
OUT="$AV_ROOT/lab/runs/practice-e"
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
git -C "$W" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "scratch 在某個 git repo 裡" >&2; exit 2; }
bash "$AV_ROOT/lab/tools/home-diff.sh" mark

bash "$AV_ROOT/lab/tools/agent-copy.sh" "$W/neutral"
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench" && python -I -B "$S/make_hard.py" "$W/bench"
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench-nospec" --no-spec && python -I -B "$S/make_hard.py" "$W/bench-nospec"
python -I -B "$AV_ROOT/lab/practice-e/harness/check_hard.py" "$W/bench"

ALL="d01 d02 d03 d04 d05 d06 d07 d08 d09 d10 d11 d12 d13 d14 d15 d16 d17 d18 d19 d20"
C="python -I -B $S/run_codex.py"
R="python -I -B $B/run_reviewer.py"
COMMON="--schema --per-call 0.2 --jobs 3"

$C "$W/bench" "$W/s-pilot-codex" "$OUT/pilot-codex" d16 --k 1 --jobs 1                       # 試跑，不計分
$R "$W/bench" "$W/s-claude-haiku" "$OUT/claude-haiku" $ALL --k 2 --cap 0.5 $COMMON
$C "$W/bench" "$W/s-codex" "$OUT/codex" $ALL --k 2 --jobs 3
$R "$W/bench-nospec" "$W/s-claude-haiku-nospec" "$OUT/claude-haiku-nospec" d19 d20 --k 2 --cap 0.1 $COMMON
$C "$W/bench-nospec" "$W/s-codex-nospec" "$OUT/codex-nospec" d19 d20 --k 2 --jobs 2
$R "$W/bench" "$W/s-claude-opus" "$OUT/claude-opus" d19 d20 --k 2 --model claude-opus-5-5 --cap 1.0 --schema --per-call 0.5 --jobs 2

bash "$AV_ROOT/lab/tools/home-diff.sh" check || true   # ~/.codex 不在 home-diff 的範圍內，另外比對 ls -la ~/.codex
# 凍結後：python lab/tools/scrub-runs.py practice-e && python lab/tools/scrub-runs.py --check practice-e
