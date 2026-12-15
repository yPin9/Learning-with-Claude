#!/usr/bin/env bash
# 練習 A：在 repo 外建一個 git repo，重現「agent 送來的 PR #57」。
# 用法：bash make-scratch.sh <目的地> [patch]
#   目的地必須不存在、而且不在任何 git repo 裡（例如 /tmp/av-scratch/practice-a/pr）。
#   patch 預設是 pr-57.patch；給 "-" 就只建到 base（讓你自己套別的 patch）。
# 建出三個 commit：
#   1. base 工作區（Ch 6 的 make_workspace.sh：tabsplit 中性副本 + DONE.md + scripts/verify.sh）
#   2. issue #57 的重現測試                         → tag base
#   3. agent 的 PR（作者 coding-agent；說明取自同名 .msg 檔）→ tag pr
# 保險絲：所有 git 指令都用 git -C <目的地>；動手前確認目的地在 repo 外，
# init 之後確認它是自己的 git 根目錄，結束時確認課程 repo 的 HEAD 沒變。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: make-scratch.sh <dest> [patch|-]}"
PATCH="${2:-$HERE/pr-57.patch}"
if [ "$PATCH" != "-" ]; then
  PATCH="$(cd "$(dirname "$PATCH")" && pwd)/$(basename "$PATCH")"
  [ -f "$PATCH" ] || { echo "make-scratch: 找不到 patch：$2" >&2; exit 2; }
fi

REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() {
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] \
    || { echo "!!! 課程 repo 的 HEAD 改變了（原本 $REPO_HEAD），請檢查 git log" >&2; exit 3; }
}
trap check_head EXIT

[ -e "$DEST" ] && { echo "make-scratch: 拒絕：$DEST 已存在" >&2; exit 2; }
# 在建立任何資料夾之前，先檢查最近的「已存在」祖先目錄
ANC="$(dirname "$DEST")"
while [ ! -d "$ANC" ]; do ANC="$(dirname "$ANC")"; done
if git -C "$ANC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make-scratch: 拒絕：$ANC 在某個 git repo 裡；scratch 必須建在 repo 外" >&2; exit 2
fi
mkdir -p "$(dirname "$DEST")"
DEST="$(cd "$(dirname "$DEST")" && pwd -P)/$(basename "$DEST")"   # macOS 的 /tmp 是 symlink，取實體路徑

bash "$HERE/../ch06/make_workspace.sh" "$DEST" >/dev/null
[ "$(git -C "$DEST" rev-parse --show-toplevel)" = "$DEST" ] \
  || { echo "make-scratch: 拒絕：$DEST 不是自己的 git 根目錄" >&2; exit 2; }

ME=(-c user.name=maintainer -c user.email=maintainer@example.invalid)
cat "$HERE/issue-57-test.py" >> "$DEST/tests/test_settle.py"
git -C "$DEST" add -A
git -C "$DEST" "${ME[@]}" commit -q -m "issue #57：重現 0 元轉帳的測試"
git -C "$DEST" tag base

if [ "$PATCH" != "-" ]; then
  git -C "$DEST" apply --index "$PATCH"
  MSG="${PATCH%.patch}.msg"                       # pr-57.patch 的 PR 說明在 pr-57.msg
  [ -f "$MSG" ] || { MSG="$(mktemp)"; echo "agent: $(basename "$PATCH")" > "$MSG"; }
  git -C "$DEST" -c user.name=coding-agent -c user.email=agent@example.invalid commit -q -F "$MSG"
  git -C "$DEST" tag pr
fi
echo "make-scratch: $DEST"
git -C "$DEST" log --oneline --format='  %h %<(13)%an %s' | cat
