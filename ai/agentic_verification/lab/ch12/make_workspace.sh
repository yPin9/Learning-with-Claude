#!/usr/bin/env bash
# 建一個 Ch 12 的 agent 工作區：tabsplit 中性副本 + Ch 6 的 verify/Makefile/ruff.toml + 本章的 DONE.md、
# pre-commit 設定、Ch 11 的分層合約，git init 並 commit 成基準，最後裝上 pre-commit 的 git hook。
# 用法：bash make_workspace.sh <目的地（必須在任何 git repo 之外）> [--green] [--extra <要加進 tests/ 的檔案>]
#   --green：先套用 Ch 11 的 fix-b10.patch，讓基準 commit 的 pre-commit 全綠（預設保留 B10，基準是紅的）
# 需要先 source env.sh，並 export PRE_COMMIT_HOME（否則 pre-commit 會寫 ~/.cache/pre-commit）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: make_workspace.sh <dest> [--green] [--extra file]}"; shift
GREEN=0; EXTRA=""
while [ $# -gt 0 ]; do
  case "$1" in --green) GREEN=1;; --extra) EXTRA="$2"; shift;; *) echo "unknown arg $1" >&2; exit 2;; esac; shift
done
: "${PRE_COMMIT_HOME:?先 export PRE_COMMIT_HOME=\"\$AV_TC/pre-commit\"}"
[ ! -e "$DEST" ] || { echo "make_workspace: $DEST 已存在" >&2; exit 2; }
PARENT="$(mkdir -p "$(dirname "$DEST")" && cd "$(dirname "$DEST")" && pwd)"
if git -C "$PARENT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make_workspace: $PARENT 在某個 git repo 裡；工作區必須建在 repo 外" >&2; exit 2
fi
bash "$HERE/../tools/agent-copy.sh" "$DEST" >/dev/null
T="$HERE/../ch06/workspace-template"
cp "$T/ruff.toml" "$T/Makefile" "$DEST/"; cp "$T/gitignore" "$DEST/.gitignore"
cp "$HERE/workspace/DONE.md" "$DEST/DONE.md"
cp "$HERE/workspace/pre-commit-config.yaml" "$DEST/.pre-commit-config.yaml"
mkdir -p "$DEST/scripts" "$DEST/contracts"
cp "$HERE/verify.sh" "$DEST/scripts/"
cp "$HERE/../ch11/py/contracts/tabsplit.ini" "$DEST/contracts/"
if [ "$GREEN" = 1 ]; then patch -s -p1 -d "$DEST" < "$HERE/../ch11/py/patches/fix-b10.patch"; fi
if [ -n "$EXTRA" ]; then cp "$EXTRA" "$DEST/tests/"; fi
git -C "$DEST" init -q -b main
git -C "$DEST" config user.name lab; git -C "$DEST" config user.email lab@example.invalid
git -C "$DEST" add -A
git -C "$DEST" commit -q -m "base"
# pre-commit 沒有 -C 選項，只認「目前目錄所在的 repo」：進去之後先確認 toplevel 就是 DEST
( cd "$DEST" && [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] && pre-commit install >/dev/null )
git -C "$DEST" rev-parse --short HEAD
