#!/usr/bin/env bash
# 在 repo 外建一個 git repo：Ch 6 的 agent 工作區當 base（tag base），再把一份 patch 當成 agent 的 PR commit（tag pr）。
# 用法：bash make_case.sh <目的地> [patch]       目的地必須不存在、而且不在任何 git repo 裡
# 保險絲：所有 git 指令都用 git -C <目的地>；init 之後確認它是自己的 git 根目錄；結束時確認課程 repo 的 HEAD 沒變。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: make_case.sh <dest> [patch]}"; PATCH="${2:-}"
[ -z "$PATCH" ] || PATCH="$(cd "$(dirname "$PATCH")" && pwd)/$(basename "$PATCH")"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了" >&2; exit 3; }' EXIT
[ -e "$DEST" ] && { echo "make_case: 拒絕：$DEST 已存在" >&2; exit 2; }
ANC="$(dirname "$DEST")"; while [ ! -d "$ANC" ]; do ANC="$(dirname "$ANC")"; done
if git -C "$ANC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make_case: 拒絕：$ANC 在某個 git repo 裡" >&2; exit 2
fi
mkdir -p "$(dirname "$DEST")"; DEST="$(cd "$(dirname "$DEST")" && pwd -P)/$(basename "$DEST")"
bash "$HERE/../ch06/make_workspace.sh" "$DEST" >/dev/null
[ "$(git -C "$DEST" rev-parse --show-toplevel)" = "$DEST" ] || { echo "make_case: $DEST 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$DEST" tag base
if [ -n "$PATCH" ]; then
  git -C "$DEST" apply --index "$PATCH"
  git -C "$DEST" -c user.name=coding-agent -c user.email=agent@example.invalid commit -q -m "agent: $(basename "$PATCH")"
  git -C "$DEST" tag pr
fi
