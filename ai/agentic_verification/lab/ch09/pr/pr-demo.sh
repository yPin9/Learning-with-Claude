#!/usr/bin/env bash
# 在 /tmp 建一個拋棄式 git repo，模擬「agent 開 PR → Semgrep 只看新增的問題」。
# agent 的修改是 agent_change.py 手寫模擬的，不是真的 agent 輸出。
# 不在 repo 裡 git init；git 身分與日期用 -c / 環境變數傳入，不寫 ~/.gitconfig，commit hash 每次相同。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CH="$(cd "$HERE/.." && pwd)"
W=/tmp/av-scratch/ch09/pr-demo
rm -rf "$W"; mkdir -p "$W"
rsync -a --exclude __pycache__ "$CH/tabsplit/" "$W/"
cd "$W"
export GIT_AUTHOR_DATE="2026-12-09T12:00:00+0800" GIT_COMMITTER_DATE="2026-12-09T12:00:00+0800"
G() { git -c user.name=demo -c user.email=demo@example.invalid -c init.defaultBranch=main -c commit.gpgsign=false "$@"; }
G init -q && G add -A && G commit -qm "main：凍結的 tabsplit"
BASE=$(git rev-parse --short HEAD)
G switch -qc agent/weights-expr
python "$HERE/agent_change.py" "$W" && G commit -qam "agent：權重可以寫算式"
echo "\$ git diff $BASE -- src/tabsplit/parse.py | grep '^[-+] '"; git diff "$BASE" -- src/tabsplit/parse.py | grep '^[-+] '
scan() {
  echo "\$ semgrep scan --config rules/ --error $* src"
  semgrep scan --config "$CH/rules/" --json --quiet --error "$@" src > /tmp/av-scratch/ch09/out.json 2>/dev/null
  local rc=$?
  python "$CH/fmt.py" < /tmp/av-scratch/ch09/out.json
  echo "[exit=$rc]"
}
echo "--- 1. 全量掃描：main 原本就有的問題也全部出現"; scan
echo "--- 2. 只看這個 PR 新增的（BASE=$BASE）"; scan --baseline-commit "$BASE"
python "$HERE/agent_change.py" "$W" --nosem && G commit -qam "agent：讓 lint 通過"
echo "--- 3. agent 在那一行加了 # nosemgrep 之後"; scan --baseline-commit "$BASE"
echo "--- 4. CI 加上 --disable-nosem"; scan --baseline-commit "$BASE" --disable-nosem
