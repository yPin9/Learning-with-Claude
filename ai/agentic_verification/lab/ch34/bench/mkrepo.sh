#!/usr/bin/env bash
# 把基準裡的一個 diff 變成 reviewer 要審的 scratch git repo：base 一個 commit（tag base）、PR 一個 commit（tag pr）。
# 用法：bash mkrepo.sh <make_bench 的輸出資料夾> <dNN> <目的地>
#   目的地必須不存在、而且不在任何 git repo 裡（例如 /tmp/av-scratch/ch34/runs/d06-k1）。
# 保險絲（BIBLE §4）：所有 git 指令都用 git -C <目的地>；動手前確認目的地在 repo 外；
# init 之後確認它是自己的 git 根目錄；結束時確認課程 repo 的 HEAD 沒變。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH="$(cd "${1:?usage: mkrepo.sh <bench-out> <dNN> <dest>}" && pwd)"
ID="${2:?}"
DEST="${3:?}"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了" >&2; exit 3; }' EXIT

[ -e "$DEST" ] && { echo "mkrepo: 拒絕：$DEST 已存在" >&2; exit 2; }
ANC="$(dirname "$DEST")"
while [ ! -d "$ANC" ]; do ANC="$(dirname "$ANC")"; done
if git -C "$ANC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "mkrepo: 拒絕：$ANC 在某個 git repo 裡" >&2; exit 2
fi
mkdir -p "$DEST"
DEST="$(cd "$DEST" && pwd -P)"
cp -R "$BENCH/base/." "$DEST/"
export GIT_AUTHOR_DATE="2026-12-09T12:00:00+08:00" GIT_COMMITTER_DATE="2026-12-09T12:00:00+08:00"
git -C "$DEST" init -q -b main
[ "$(git -C "$DEST" rev-parse --show-toplevel)" = "$DEST" ] || { echo "mkrepo: $DEST 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$DEST" add -A
git -C "$DEST" -c user.name=maintainer -c user.email=maintainer@example.invalid commit -q -m "tabsplit"
git -C "$DEST" tag base
git -C "$DEST" apply --index "$BENCH/diffs/$ID/change.diff"
git -C "$DEST" -c user.name=coding-agent -c user.email=agent@example.invalid commit -q -F "$BENCH/diffs/$ID/pr.md"
git -C "$DEST" tag pr
echo "mkrepo: $DEST（$ID，base..pr）"
