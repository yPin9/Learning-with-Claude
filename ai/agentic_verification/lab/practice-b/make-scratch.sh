#!/usr/bin/env bash
# 練習 B：在 repo 外建一個要裝護欄的 git repo。
# 用法：bash make-scratch.sh <目的地> [--solution]
#   目的地必須不存在、而且不在任何 git repo 裡（例如 /tmp/av-scratch/practice-b/mine）。
#   預設放起始檔（starter/，你要填的空設定）；--solution 放參考解答。
# 內容：tabsplit 中性副本（lab/tools/agent-copy.sh；B4、B9、B10、B11 都還在）
#       + 起始檔或參考解答 + 現成工具：scripts/check_deps.py（Ch 10）、agent/ 底下 Ch 12 的三支 hook
#       + agent/install_trusted.sh、Makefile（Ch 6）、DONE.md；參考解答另外放 contracts/layers.ini（Ch 11 的 tabsplit.ini 原封不動）
# git init、commit 成 base（tag base），最後 pre-commit install。
# 保險絲：所有 git 指令都用 git -C；動手前確認目的地在 repo 外；init 後確認它是自己的 git 根目錄；
#         結束時確認課程 repo 的 HEAD 沒變。需要先 source env.sh 並 export PRE_COMMIT_HOME。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="$(cd "$HERE/.." && pwd)"
DEST="${1:?usage: make-scratch.sh <dest> [--solution]}"; KIND="${2:-starter}"
case "$KIND" in starter|--starter) KIND=starter;; --solution) KIND=solution;; *) echo "make-scratch: 不認得 $KIND" >&2; exit 2;; esac
: "${PRE_COMMIT_HOME:?先 export PRE_COMMIT_HOME=\"\$AV_TC/pre-commit\"}"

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

bash "$LAB/tools/agent-copy.sh" "$DEST" >/dev/null
(cd "$HERE/given" && tar cf - .) | (cd "$DEST" && tar xf -)
(cd "$HERE/$KIND" && tar cf - --exclude ./ci.sh .) | (cd "$DEST" && tar xf -)   # ci.sh 是 CI 端的腳本，不放進 repo
mv "$DEST/pre-commit-config.yaml" "$DEST/.pre-commit-config.yaml"
cp "$LAB/ch10/check_deps.py" "$DEST/scripts/"
cp "$LAB/ch12/hooks/post_edit_check.py" "$LAB/ch12/hooks/stop_gate.py" "$LAB/ch12/hooks/guard_git.py" "$DEST/agent/"
if [ "$KIND" = solution ]; then mkdir -p "$DEST/contracts"; cp "$LAB/ch11/py/contracts/tabsplit.ini" "$DEST/contracts/layers.ini"; fi
cp "$LAB/ch06/workspace-template/gitignore" "$DEST/.gitignore"

git -C "$DEST" init -q -b main
[ "$(git -C "$DEST" rev-parse --show-toplevel)" = "$DEST" ] \
  || { echo "make-scratch: 拒絕：$DEST 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$DEST" config user.name lab; git -C "$DEST" config user.email lab@example.invalid
git -C "$DEST" add -A
git -C "$DEST" commit -q -m "base（$KIND）"
git -C "$DEST" tag base
# pre-commit 沒有 -C 選項，只認「目前目錄所在的 repo」：進去之後先確認 toplevel 就是 DEST
( cd "$DEST" && [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] && pre-commit install >/dev/null )
echo "make-scratch: $DEST（$KIND）"
