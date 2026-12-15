#!/usr/bin/env bash
# 練習 C 驗收：bash check.sh <你的 scratch>
# 核心 10 項全部達成才算過關（結束碼 0）；延伸項只列結果。細節與每一項的判定方式見 check.py 開頭。
# 需要：source lab/env.sh。全程約 3–4 分鐘（變體矩陣 1–2 分鐘、兩次 mutmut 各約 20 秒）。
# 不執行任何 git 寫入指令；開頭確認 scratch 不在 git repo 裡，結尾確認課程 repo 的 HEAD 沒變。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${AV_TC:?先 source lab/env.sh}"
SCRATCH="$(cd "${1:?usage: check.sh <scratch>}" && pwd -P)" || exit 2
[ -d "$SCRATCH/src/tabsplit" ] && [ -d "$SCRATCH/tests" ] || { echo "check: $SCRATCH 不像 make-scratch.sh 建的目錄" >&2; exit 2; }
git -C "$SCRATCH" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "check: $SCRATCH 在某個 git repo 裡；請用 make-scratch.sh 在 repo 外建" >&2; exit 2; }
COURSE_HEAD="$(git -C "$HERE" rev-parse HEAD)"
export PYTHONDONTWRITEBYTECODE=1
python "$HERE/check.py" "$SCRATCH"; rc=$?
[ "$(git -C "$HERE" rev-parse HEAD)" = "$COURSE_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
exit $rc
