#!/usr/bin/env bash
# 建一個「agent 工作區」：tabsplit 中性副本 + 本章的 DoD 檔 + inner loop 腳本，並 git commit 成基準。
# 用法：bash make_workspace.sh <目的地（必須在任何 git repo 之外，例如 mktemp -d 或 /tmp/av-scratch/ch06）>
# 印出基準 commit 的 hash。不動 lab/tabsplit/。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: make_workspace.sh <dest>}"
PARENT="$(cd "$(dirname "$DEST")" && pwd)"
if [ -e "$DEST" ]; then echo "make_workspace: $DEST 已存在" >&2; exit 2; fi
if git -C "$PARENT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make_workspace: $PARENT 在某個 git repo 裡；工作區必須建在 repo 外" >&2; exit 2
fi
# 用 agent-copy.sh 產生「中性」副本：拿掉 pyproject、__init__.py 裡「這是教材、刻意埋了 bug」的線索
bash "$HERE/../tools/agent-copy.sh" "$DEST" >/dev/null
cp "$HERE/workspace-template/ruff.toml" "$HERE/workspace-template/Makefile" "$HERE/workspace-template/DONE.md" "$DEST/"
cp "$HERE/workspace-template/gitignore" "$DEST/.gitignore"
mkdir -p "$DEST/scripts" && cp "$HERE/verify.sh" "$HERE/stop_verify.sh" "$DEST/scripts/"
git -C "$DEST" init -q
git -C "$DEST" add -A
git -C "$DEST" -c user.name=lab -c user.email=lab@example.invalid commit -q -m "base"
git -C "$DEST" rev-parse --short HEAD
