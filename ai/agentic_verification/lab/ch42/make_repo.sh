#!/usr/bin/env bash
# Ch 42：在 repo 外建一個 scratch git repo：main = tabsplit 原樣（12 個 bug 都在），每個 prs/*.patch 一條分支。
# 用法：bash make_repo.sh <絕對路徑，必須在任何 git repo 之外>
# 安全：拒絕課程 repo 內的路徑；上一層若在某個 git repo 裡也拒絕（2026-12-09 的事故就是 git 往上找到課程 repo）；
#       git init 之後確認 show-toplevel 就是這個目錄；所有 git 指令都是 git -C；不讀使用者的 git 設定。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: make_repo.sh <dest>}"
case "$DEST" in /*) ;; *) echo "make_repo: 要絕對路徑" >&2; exit 2;; esac
COURSE="$(git -C "$HERE" rev-parse --show-toplevel)"
case "$DEST/" in "$COURSE"/*) echo "make_repo: 拒絕課程 repo 內的路徑 $DEST" >&2; exit 2;; esac
mkdir -p "$(dirname "$DEST")"
if git -C "$(dirname "$DEST")" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make_repo: $(dirname "$DEST") 在某個 git repo 裡，拒絕" >&2; exit 2
fi
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_DATE="2026-12-10T09:00:00+08:00" GIT_COMMITTER_DATE="2026-12-10T09:00:00+08:00"
g() { git -C "$DEST" -c user.name=dev -c user.email=dev@example.invalid "$@"; }

rm -rf "$DEST"; mkdir -p "$DEST"
rsync -a --exclude .pytest_cache --exclude .ruff_cache --exclude __pycache__ "$HERE/../tabsplit/" "$DEST/"
g init -q -b main
[ "$(g rev-parse --show-toplevel)" = "$(cd "$DEST" && pwd -P)" ] || { echo "make_repo: show-toplevel 不符" >&2; exit 3; }
g add -A; g commit -qm "base: tabsplit"
for p in "$HERE"/prs/*.patch; do
  b="$(basename "$p" .patch)"
  g checkout -q -b "$b" main
  g apply "$p"; g add -A; g commit -qm "$b"
done
g checkout -q main
echo "make_repo: $DEST  main=$(g rev-parse --short HEAD)  分支：$(g branch --format='%(refname:short)' | grep -v '^main$' | tr '\n' ' ')"
