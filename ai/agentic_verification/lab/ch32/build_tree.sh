#!/usr/bin/env bash
# 建一棵「中性副本 + 某個修法」的樹，給 harness 評分或給 verifier 當工作目錄。
#   bash build_tree.sh <目的地（repo 外）> [修法.diff]
# agent-copy.sh 會拒絕 repo 內的目的地；git apply 在非 repo 目錄裡等同 patch -p1。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$1"; DIFF="${2:-}"
bash "$HERE/../tools/agent-copy.sh" "$DEST" >/dev/null
DEST="$(cd "$DEST" && pwd -P)"
if git -C "$DEST" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "build_tree: $DEST 在 git repo 裡，停止" >&2; exit 2
fi
if [ -n "$DIFF" ] && [ -s "$DIFF" ]; then
  git -C "$DEST" apply "$(cd "$(dirname "$DIFF")" && pwd)/$(basename "$DIFF")"
fi
echo "$DEST"
