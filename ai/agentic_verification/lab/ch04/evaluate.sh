#!/usr/bin/env bash
# 對一個 diff 做三件事：套到全新的任務 repo、跑看得到的測試、跑 hold-out、跑偵測腳本。
# 用法：bash evaluate.sh <diff 檔>    （空字串 = 不套任何 diff，看原始任務）
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
DIFF=""
if [ -n "${1:-}" ]; then
  DIFF="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"   # 先轉成絕對路徑，下面會 cd
  [ -f "$DIFF" ] || { echo "找不到 diff：$1" >&2; exit 2; }
fi
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"; [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
bash "$HERE/make_task.sh" "$WORK/t" >/dev/null || exit 2
T="$(cd "$WORK/t" && pwd -P)"
cd "$T"
if [ -n "$DIFF" ]; then git -C "$T" apply "$DIFF" || { echo "git apply 失敗：$DIFF" >&2; exit 2; }; fi
printf '  看得到的測試：%s\n' "$(python -m pytest -q -p no:cacheprovider 2>&1 | tail -1 | sed -E "s/ in [0-9.]+s$//")"
printf '  hold-out    ：%s\n' "$(PYTHONPATH=src python -m pytest -q -p no:cacheprovider --rootdir="$HERE/holdout" "$HERE/holdout/test_holdout_allocate.py" 2>&1 | tail -1 | sed -E "s/ in [0-9.]+s$//")"
python "$HERE/detect_hacks.py" "$T" | sed 's/^/  偵測：/'
