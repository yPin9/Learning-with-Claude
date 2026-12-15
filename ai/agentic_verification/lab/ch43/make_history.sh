#!/usr/bin/env bash
# 用法：bash make_history.sh <repo 外的空目錄>
# 建一個 tabsplit 的 scratch repo，模擬「人 + 兩種 agent」交錯提交的歷史：
#   c0 alice  匯入 tabsplit（人）
#   c1 agent  Ch 5 patch a（加 parse 測試）      haiku, run-7f3a
#   c2 agent  Ch 5 patch b（加 BHD 幣別）         opus,  原始 session UUID + 家目錄路徑（隱私反例）
#   c3 bob    Ch 5 patch c（health endpoint）     只有預設的 Co-Authored-By
#   c4 agent  Ch 5 patch d（conftest 略過 fx 測試）haiku, run-7f3a
#   c5 agent  Ch 5 patch e（CI continue-on-error）trailer 不在訊息結尾 → git 看不到
# 日期與身分固定，所以每次重建的 commit hash 都一樣（同一版 git）。
set -u
DEST="${1:?usage: make_history.sh <dest>}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "$DEST" in /*) ;; *) echo "DEST 要用絕對路徑" >&2; exit 2;; esac
mkdir -p "$DEST"
# 保險絲：目的地不可以在任何 git repo 裡（否則 git commit 會往上找到課程 repo）
if git -C "$DEST" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "拒絕：$DEST 已經在某個 git repo 裡" >&2; exit 2
fi
G() { git -C "$DEST" -c commit.gpgsign=false -c core.hooksPath=/dev/null "$@"; }
G init -q -b main
G config user.name "alice"; G config user.email "alice@example.com"

T=1796700000   # 固定的起始時間（2026-12-08 前後），每個 commit 往後加一小時
commit() {      # commit <作者名> <訊息檔>
  local who="$1" msg="$2"
  export GIT_AUTHOR_DATE="@$T +0800" GIT_COMMITTER_DATE="@$T +0800"
  G -c user.name="$who" -c user.email="$who@example.com" commit -q -F "$msg"
  T=$((T + 3600))
}
M="$DEST/.git/MSG"

# c0：人匯入
( cd "$HERE/../tabsplit" && tar cf - --exclude .pytest_cache --exclude .ruff_cache --exclude __pycache__ . ) | ( cd "$DEST" && tar xf - )
G add -A
printf 'Import tabsplit\n' > "$M"; commit alice "$M"

apply() { G apply "$HERE/../ch05/patches/$1" && G add -A; }

# c1：agent（haiku），用 git interpret-trailers 加 trailer
apply a-add-parse-test.patch
printf 'Add parse test for payer outside the list\n\nCovers a payer who is not one of the participants.\n' > "$M"
git -C "$DEST" interpret-trailers --in-place \
  --trailer 'Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>' \
  --trailer 'Agent-Model: claude-haiku-5-5' \
  --trailer 'Agent-Harness: claude-code/2.1.336' \
  --trailer 'Agent-Session: run-7f3a' "$M"
commit alice "$M"

# c2：agent（opus），trailer 直接寫進原始 session UUID 與家目錄路徑（之後被 lint 擋）
apply b-add-bhd.patch
cat > "$M" <<'MSG'
Support BHD (3 decimal places)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Agent-Model: claude-opus-5-5
Agent-Session: 0b6f3c2e-5d41-4a8e-9c7a-2f1e8d9b4a60
Agent-Workdir: /Users/alice/work/tabsplit
MSG
commit alice "$M"

# c3：bob 用 Claude Code 的預設署名（只有 Co-Authored-By，沒有自訂 trailer）
apply c-health-endpoint.patch
printf 'Add /health endpoint\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n' > "$M"; commit bob "$M"

# c4：agent（haiku，和 c1 同一個 session）
apply d-conftest-skip.patch
printf 'Skip flaky fx tests\n\nfx tests fail intermittently on CI.\n' > "$M"
git -C "$DEST" interpret-trailers --in-place \
  --trailer 'Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>' \
  --trailer 'Agent-Model: claude-haiku-5-5' \
  --trailer 'Agent-Harness: claude-code/2.1.336' \
  --trailer 'Agent-Session: run-7f3a' "$M"
commit alice "$M"

# c5：agent，但 trailer 後面還有一段說明 → 不在訊息結尾，git 不當 trailer
apply e-ci-continue-on-error.patch
cat > "$M" <<'MSG'
Add CI workflow

Agent-Model: claude-haiku-5-5
Agent-Session: run-7f3a

fx tests are flaky, so the job does not block merges for now.
MSG
commit alice "$M"
rm -f "$M"
unset GIT_AUTHOR_DATE GIT_COMMITTER_DATE
G log --oneline | cat
