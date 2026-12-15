#!/usr/bin/env bash
# Ch 34 的 agent 呼叫（2026-12-10 實際執行，輸出凍結在本資料夾）。會花錢，不在 lab/ch34/run.sh 裡。
# 重跑的結果會和凍結的版本不同。全部在 repo 外的 /tmp/av-scratch/ch34 進行；每次呼叫一個全新的 scratch repo。
#   pilot/                 試跑 1 次（d16，不在示範集裡），確認 --json-schema、工具清單與單次花費
#   claude-haiku/          示範：d15 d04 d06 d14 d01 d10 各 3 次；之後加跑 d18（M1）3 次
#   claude-haiku-nospec/   消融：--no-spec 的基準（docstring 規格拿掉），d15 d04 d14 d18 各 3 次
# 實際回覆的模型、花費、prompt 與 rubric 的雜湊記在各資料夾的 meta.tsv。
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/env.sh"
B="$AV_ROOT/lab/ch34/bench"
W=/tmp/av-scratch/ch34
OUT="$AV_ROOT/lab/runs/ch34"
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
bash "$AV_ROOT/lab/tools/home-diff.sh" mark

bash "$AV_ROOT/lab/tools/agent-copy.sh" "$W/neutral"
python "$B/make_bench.py" "$W/neutral" "$W/bench"
python "$B/make_bench.py" "$W/neutral" "$W/bench-nospec" --no-spec
python "$B/check_bench.py" "$W/bench"

R="python $B/run_reviewer.py"
COMMON="--schema --per-call 0.2 --jobs 3"
$R "$W/bench" "$W/pilot-scratch" "$OUT/pilot" d16 --k 1 --cap 0.3 $COMMON
$R "$W/bench" "$W/scratch" "$OUT/claude-haiku" d15 d04 d06 d14 d01 d10 --k 3 --cap 1.0 $COMMON
$R "$W/bench" "$W/scratch" "$OUT/claude-haiku" d18 --k 3 --cap 0.3 $COMMON
$R "$W/bench-nospec" "$W/scratch-nospec" "$OUT/claude-haiku-nospec" d15 d04 d14 d18 --k 3 --cap 0.5 $COMMON

bash "$AV_ROOT/lab/tools/home-diff.sh" check
# 凍結後：python lab/tools/scrub-runs.py && python lab/tools/scrub-runs.py --check
