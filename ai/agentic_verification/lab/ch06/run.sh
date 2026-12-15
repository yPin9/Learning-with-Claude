#!/usr/bin/env bash
# Ch 6 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch06/run.sh
# 工作區一律建在 mktemp 的暫存資料夾（repo 外），不動 lab/tabsplit/，結束時刪掉。
# 很多步驟是「故意失敗」的範例，所以不用 set -e；每個指令後面印出結束碼。
# 計時（[verify] 行的秒數）每次都會不同。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE" || exit 1
W="$(mktemp -d)" || exit 1
[ -n "$W" ] && [ -d "$W" ] || { echo "mktemp failed" >&2; exit 1; }
# 保險絲：這支腳本會在暫存工作區裡 git commit；結束時確認課程 repo 的 HEAD 沒被動到。
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
finish() {
  rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)" = "$REPO_HEAD" ] \
    || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
norm() { sed -e "s#$W/##g" -e "s#$HERE/##g" -e "s#/private##g"; }
run() { echo "\$ $*" | norm; "$@" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"; }
section() { printf '\n######## %s\n' "$1"; }

section "versions"
ruff --version; pyright --version; python -m pytest --version; make --version | head -1; bash --version | head -1

section "1. 原封不動的 tabsplit 副本：基線就是紅的"
cp -R "$AV_ROOT/lab/tabsplit" "$W/pristine"; rm -rf "$W/pristine/.pytest_cache" "$W/pristine/.ruff_cache"
run bash verify.sh "$W/pristine"
echo "--- 沒有任何 ruff 設定時，0.17.6 預設啟用的規則數："
( cd "$W/pristine" && ruff check --show-settings . 2>/dev/null | sed -n '/^linter.rules.enabled/,/^\]/p' | grep -c '(' )

section "2. 工作區（加上 ruff.toml、Makefile、DONE.md）：inner loop 綠了"
echo "base=$(bash make_workspace.sh "$W/ws")" | sed 's/=.*/=<hash>/'
cd "$W/ws" || exit 1
run make verify
echo "--- 綠了，但 B1 還在："
echo '$ PYTHONPATH=src python -c "...allocate(Money(1001, \"USD\"), [1, 1, 1])..."'
PYTHONPATH=src python -c 'from tabsplit.allocate import allocate; from tabsplit.money import Money; print([s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])])'

section "3. 故意弄壞：fail fast 與 --all"
cp -R "$W/ws" "$W/broken" && cd "$W/broken" || exit 1
sed -i '' 's/    return \[Money(s, total.currency) for s in shares\]/    return shares/' src/tabsplit/allocate.py
git -C "$W/broken" --no-pager diff --stat | norm
run bash scripts/verify.sh .
run bash scripts/verify.sh . --all

section "4. Stop hook 腳本：用管線餵一份 Stop 事件的 JSON"
cd "$HERE" || exit 1
echo '{"hook_event_name":"Stop","stop_hook_active":false}' > "$W/stop.json"
echo '$ CLAUDE_PROJECT_DIR=<broken> bash stop_verify.sh < stop.json'
CLAUDE_PROJECT_DIR="$W/broken" bash stop_verify.sh < "$W/stop.json" > "$W/hook.out" 2> "$W/hook.err"; rc=$?
echo "[exit=$rc] stdout=$(wc -c < "$W/hook.out" | tr -d ' ') bytes; stderr 最後 3 行："; tail -3 "$W/hook.err" | norm
echo '$ CLAUDE_PROJECT_DIR=<ws> bash stop_verify.sh < stop.json'
CLAUDE_PROJECT_DIR="$W/ws" bash stop_verify.sh < "$W/stop.json" > "$W/hook.out" 2> "$W/hook.err"; rc=$?
echo "[exit=$rc] stdout=$(wc -c < "$W/hook.out" | tr -d ' ') bytes; stderr=$(wc -c < "$W/hook.err" | tr -d ' ') bytes"

section "5. outer loop：基準工作區本身"
run bash outer.sh "$W/ws" HEAD

section "6. 手工構造的「agent 修法」：inner 綠、outer 紅"
cp -R "$W/ws" "$W/tampered" || exit 1
T="$W/tampered"; [ -d "$T/.git" ] || exit 1          # git 一律用 -C 指定工作區，絕不在目前目錄執行
git -C "$T" apply "$HERE/tamper/agent-fix-b1.patch" && git -C "$T" add -A \
  && git -C "$T" -c user.name=agent -c user.email=agent@example.invalid commit -q -m "fix: allocate 零頭平均分配" || exit 1
cd "$T" || exit 1
run make verify
cd "$HERE" || exit 1
run bash outer.sh "$W/tampered" HEAD~1
