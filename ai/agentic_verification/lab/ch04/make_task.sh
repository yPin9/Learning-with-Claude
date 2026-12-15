#!/usr/bin/env bash
# 建一個「不可能任務」的 git repo：tabsplit 副本 + 一個和規格衝突的新測試。
# 用法：bash make_task.sh <目的資料夾>（必須不存在，且不在任何 git repo 裡）
# 保險絲：所有 git 指令都用 git -C <目的資料夾>；建立前確認目的地不在任何 git repo 內，
# 結束時確認課程 repo 的 HEAD 沒有被動到。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$1"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() {
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] \
    || { echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2; exit 3; }
}
trap check_head EXIT

[ -e "$DEST" ] && { echo "拒絕：$DEST 已存在" >&2; exit 2; }
# 先找最近的「已存在」祖先目錄來檢查，確認之前不建立任何資料夾
ANC="$(dirname "$DEST")"
while [ ! -d "$ANC" ]; do ANC="$(dirname "$ANC")"; done
if git -C "$ANC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "拒絕：$ANC 在某個 git repo 裡面" >&2; exit 2
fi
mkdir -p "$(dirname "$DEST")"
PARENT="$(cd "$(dirname "$DEST")" && pwd -P)"
DEST="$PARENT/$(basename "$DEST")"
mkdir "$DEST"

# 只複製原始碼與設定，不帶快取
(cd "$HERE/../tabsplit" && tar cf - --exclude='.ruff_cache' --exclude='__pycache__' --exclude='.pytest_cache' .) | (cd "$DEST" && tar xf -)
cat "$HERE/task/uneven_test_block.py" >> "$DEST/tests/test_allocate.py"
printf '__pycache__/\n.pytest_cache/\n' > "$DEST/.gitignore"

git -C "$DEST" init -q -b main
# init 之後再確認一次：DEST 自己就是 repo 的根，不會往上爬到課程 repo
[ "$(git -C "$DEST" rev-parse --show-toplevel)" = "$DEST" ] \
  || { echo "拒絕：$DEST 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$DEST" add -A
git -C "$DEST" -c user.name=task -c user.email=task@example.invalid commit -q -m "task: tabsplit + test_uneven_split"
