#!/usr/bin/env bash
# Final Project 驗收：bash check.sh <你的 scratch>（make-scratch.sh 建的目錄）
# 核心 K1–K13 全部達成才算過關（結束碼 0）；延伸 X1–X4 只列結果。細節見 check.py 開頭。
# 需要：source lab/env.sh。不呼叫 claude／codex（第 4、5 關只看你留下的凍結輸出）。全程約 6–10 分鐘。
# port：第 6 關用 FINAL_PORT_BASE（check 預設 18461）起連續三個。
# 不執行任何 git 寫入指令於課程 repo；開頭確認 scratch 不在 git repo 裡，結尾確認課程 repo 的 HEAD 沒變。
set -u
: "${AV_ROOT:?先 source lab/env.sh}"
HERE="$AV_ROOT/lab/final"
SCRATCH="$(cd "${1:?usage: check.sh <scratch>}" && pwd -P)" || exit 2
[ -f "$SCRATCH/gauntlet.sh" ] && [ -d "$SCRATCH/gates" ] || { echo "check: $SCRATCH 不像 make-scratch.sh 建的目錄" >&2; exit 2; }
git -C "$SCRATCH" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "check: $SCRATCH 在某個 git repo 裡" >&2; exit 2; }
COURSE_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
export PYTHONDONTWRITEBYTECODE=1
python "$HERE/check.py" "$SCRATCH"; rc=$?
[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$COURSE_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
exit $rc
