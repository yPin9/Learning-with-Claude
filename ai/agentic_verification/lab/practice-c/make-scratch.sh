#!/usr/bin/env bash
# 練習 C：在 repo 外建一個工作目錄（不是 git repo；這個練習用不到 git）。
# 用法：bash make-scratch.sh <目的地> [--solution]
#   目的地必須不存在、而且不在任何 git repo 裡（例如 /tmp/av-scratch/practice-c/mine）。
#   預設放起始檔（starter/：兩個只有說明與 import 的測試檔）；--solution 放參考解答（修好的 src + 測試）。
# 內容：tabsplit 中性副本（lab/tools/agent-copy.sh）
#       + tests/conftest.py（given/，Hypothesis 的 dev / ci / mutation 三種 profile）
#       + tests/ref_fx.py（Ch 20 的 Decimal 參考實作，原封不動）
#       + tools/taut_detect.py（Ch 14）、tools/tally.py（Ch 17）
#       + pyproject.toml 末尾加上 Ch 17 的 [tool.mutmut] 設定（use_git_change_detection = false）
# 保險絲：動手前確認目的地在 repo 外；結束時確認課程 repo 的 HEAD 沒變。不執行任何 git 寫入指令。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="$(cd "$HERE/.." && pwd)"
DEST="${1:?usage: make-scratch.sh <dest> [--solution]}"; KIND="${2:-starter}"
case "$KIND" in starter|--starter) KIND=starter;; --solution) KIND=solution;; *) echo "make-scratch: 不認得 $KIND" >&2; exit 2;; esac

REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() {
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] \
    || { echo "!!! 課程 repo 的 HEAD 改變了（原本 $REPO_HEAD），請檢查 git log" >&2; exit 3; }
}
trap check_head EXIT

[ -e "$DEST" ] && { echo "make-scratch: 拒絕：$DEST 已存在" >&2; exit 2; }
ANC="$(dirname "$DEST")"
while [ ! -d "$ANC" ]; do ANC="$(dirname "$ANC")"; done
if git -C "$ANC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make-scratch: 拒絕：$ANC 在某個 git repo 裡；scratch 必須建在 repo 外" >&2; exit 2
fi
mkdir -p "$(dirname "$DEST")"
DEST="$(cd "$(dirname "$DEST")" && pwd -P)/$(basename "$DEST")"   # macOS 的 /tmp 是 symlink，取實體路徑
export PYTHONDONTWRITEBYTECODE=1

if [ "$KIND" = solution ]; then
  T="$(mktemp -d)"; trap 'rm -rf "$T"; check_head' EXIT
  bash "$LAB/tools/agent-copy.sh" "$T/neutral" >/dev/null
  python "$HERE/variants.py" "$T/neutral" "$DEST" fixed      # 參考解答的 src = variants.py 的 fixed
else
  bash "$LAB/tools/agent-copy.sh" "$DEST" >/dev/null
fi
rm -rf "$DEST/.ruff_cache"
mkdir -p "$DEST/tools"
cp "$HERE/given/tests/conftest.py" "$LAB/ch20/py/ref_fx.py" "$DEST/tests/"
cp "$LAB/ch14/taut_detect.py" "$LAB/ch17/py/tally.py" "$DEST/tools/"
cp "$HERE/$KIND/tests/"*.py "$DEST/tests/"
printf '\n%s\n' "$(cat "$LAB/ch18/mutmut.toml")" >> "$DEST/pyproject.toml"    # Ch 17 的設定，Ch 18 抽成獨立檔
echo "make-scratch: $DEST（$KIND）"
