#!/usr/bin/env bash
# Ch 46：建出要自評的 tabsplit 狀態。用法：bash make_states.sh <目的地>（必須不存在、在任何 git repo 外）
#   start  lab/tabsplit 的副本（排除快取）：起點
#   b      練習 B 參考解答（make-scratch.sh --solution；git repo + pre-commit install）
#   c      練習 C 參考解答（make-scratch.sh --solution；修好 B1–B8 的 src + 測試）
#   bc     b 的護欄 + c 的 src、tests、tools、pyproject.toml（兩份參考解答疊在一起，沒有任何調整）
#   fix    bc + fix_rest.py 的六處改動（本章自己加的，不是任何練習的參考解答）
# 保險絲：git 只在練習 B 的 make-scratch.sh 裡、以 git -C 對 scratch 執行；結束時確認課程 repo 的 HEAD 沒變。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="$(cd "$HERE/.." && pwd)"
D="${1:?usage: make_states.sh <dest>}"
: "${PRE_COMMIT_HOME:?先 export PRE_COMMIT_HOME=\"\$AV_TC/pre-commit\"}"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
[ -e "$D" ] && { echo "make_states: 拒絕：$D 已存在" >&2; exit 2; }
mkdir -p "$D"
git -C "$D" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "make_states: 拒絕：$D 在 git repo 裡" >&2; exit 2; }
D="$(cd "$D" && pwd -P)"
export PYTHONDONTWRITEBYTECODE=1

mkdir "$D/start"
(cd "$LAB/tabsplit" && tar cf - --exclude .pytest_cache --exclude .ruff_cache --exclude __pycache__ .) | (cd "$D/start" && tar xf -)
bash "$LAB/practice-b/make-scratch.sh" "$D/b" --solution
bash "$LAB/practice-c/make-scratch.sh" "$D/c" --solution
cp -R "$D/b" "$D/bc"
rm -rf "$D/bc/src" "$D/bc/tests"
cp -R "$D/c/src" "$D/c/tests" "$D/c/tools" "$D/c/pyproject.toml" "$D/bc/"
cp -R "$D/bc" "$D/fix"
python -B "$HERE/fix_rest.py" "$D/fix"
echo "make_states: $D/{start,b,c,bc,fix}"
