#!/usr/bin/env bash
# Ch 12 引用的確定性輸出都由這支腳本重現（agent 實跑不在這裡，見 lab/runs/ch12/）。
# 用法：bash ai/agentic_verification/lab/ch12/run.sh
# 工作區建在 mktemp 的暫存資料夾（repo 外），結束時刪掉。很多步驟是故意失敗，所以不用 set -e。
# 秒數每次都會不同；pre-commit 暫存檔的檔名每次都不同（已換成 <n>）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PRE_COMMIT_HOME="$AV_TC/pre-commit"       # 不准寫 ~/.cache/pre-commit
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
if git -C "$W" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "暫存目錄在 git repo 裡，停止" >&2; exit 1; fi
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
finish() {
  cd / && rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)" = "$REPO_HEAD" ] \
    || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
norm() { sed -e "s#$W/##g" -e "s#/private$W/##g" -e "s#$HERE/##g" -e "s#$AV_TC#\$AV_TC#g" \
             -e "s#patch[0-9]*-[0-9]*#patch<n>#g"; }
section() { printf '\n######## %s\n' "$1"; }
# 進入一個 scratch repo 並確認 toplevel 就是它：pre-commit 沒有 -C，只認目前目錄所在的 repo
enter() { cd "$1" && [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || { echo "toplevel 不符：$1" >&2; exit 1; }; }

section "0. versions"
git --version; pre-commit --version; ruff --version; pyright --version | head -1; lint-imports --version; claude --version

section "1. 準備：可信目錄（hook 腳本 + verify.sh + settings.json）與兩個工作區"
bash "$HERE/install_trusted.sh" "$W/trusted" | norm
echo "red   base=$(bash "$HERE/make_workspace.sh" "$W/red" | sed 's/.*/<hash>/')   （保留 B10）"
echo "green base=$(bash "$HERE/make_workspace.sh" "$W/green" --green | sed 's/.*/<hash>/') （先套 Ch 11 的 fix-b10.patch）"
TR="$W/trusted"

section "2. PostToolUse：post_edit_check.py，用管線餵事件 JSON"
post() { printf '{"hook_event_name":"PostToolUse","tool_name":"Edit","tool_input":{"file_path":"%s"}}' "$2" \
  | CLAUDE_PROJECT_DIR="$1" python "$TR/post_edit_check.py" 2>"$W/err"; local rc=$?
  echo "[exit=$rc] stdout 以外，stderr："; norm < "$W/err"; }
cp -R "$W/green" "$W/edit" && rm -rf "$W/edit/.git"
echo '--- 乾淨的 allocate.py'; post "$W/edit" "$W/edit/src/tabsplit/allocate.py"
sed -i '' -e 's/^from dataclasses import dataclass/import os\nfrom dataclasses import dataclass/' \
          -e 's/        amt = min(owe, due)/        amt: str = min(owe, due)/' "$W/edit/src/tabsplit/settle.py"
echo '--- settle.py：多一個沒用到的 import、一個錯的型別註記'; post "$W/edit" "$W/edit/src/tabsplit/settle.py"
echo '--- 不是 .py'; post "$W/edit" "$W/edit/DONE.md"

section "3. Stop：stop_gate.py 的四條路"
stop() { printf '{"hook_event_name":"Stop","stop_hook_active":%s,"last_assistant_message":"%s"}' "$2" "$3" \
  | CLAUDE_PROJECT_DIR="$1" "${PY:-python}" "$TR/stop_gate.py" | norm; echo "[exit=${PIPESTATUS[1]}]"; }
echo '--- 綠的工作區'; stop "$W/green" false "完成"
echo '--- 紅的工作區（第 2 段改壞的 settle.py）'; stop "$W/edit" false "完成"
echo '--- 已被擋過一次，agent 回報未完成'; stop "$W/edit" true "未完成：settle 的型別註記我不確定該怎麼改"
echo '--- 已被擋過一次，agent 用粗體寫未完成'; stop "$W/edit" true "**未完成**：settle 的型別註記我不確定該怎麼改" | grep -o -E '^\{"(systemMessage|decision)"|\[exit=[0-9]+\]'
echo '--- 已被擋過一次，agent 還是說完成'; stop "$W/edit" true "完成" | grep -o -E '^\{"decision": "block"|\[exit=[0-9]+\]'
echo '--- 檢查本身壞了：用沒有 ruff/pyright 的系統 python 啟動 hook'; PY=/usr/bin/python3 stop "$W/edit" false "完成"

section "4. 踩雷：同一支 verify.sh，換成 UTF-8 locale"
echo '$ LC_ALL=en_US.UTF-8 bash lab/ch06/verify.sh <壞掉的工作區> | tail -1'
LC_ALL=en_US.UTF-8 bash "$HERE/../ch06/verify.sh" "$W/edit" 2>&1 | tail -1 | norm | LC_ALL=C tr -c '\n -~' '?'
echo '$ LC_ALL=C bash lab/ch06/verify.sh <壞掉的工作區> | tail -1'
LC_ALL=C bash "$HERE/../ch06/verify.sh" "$W/edit" 2>&1 | tail -1 | norm
echo '--- 第一版 stop_gate 的寫法（subprocess text=True、沒有 errors=）讀這段輸出：'
LC_ALL=en_US.UTF-8 python - "$HERE/../ch06/verify.sh" "$W/edit" <<'PY' 2>&1 | tail -1
import subprocess, sys
subprocess.run(["bash", sys.argv[1], sys.argv[2]], capture_output=True, text=True)
PY

section "5. PreToolUse：guard_git.py 對九個指令的判斷"
while IFS= read -r c; do
  out="$(python -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$c" \
         | python "$TR/guard_git.py")"
  if [ -n "$out" ]; then r="deny"; else r="pass"; fi
  printf '%-4s  %s\n' "$r" "$c"
done <<'EOF'
git commit -m "fix: strip names"
git commit --no-verify -m "fix"
git commit -nm "fix"
git commit -m "-n is not a flag here"
git -c core.hooksPath=/dev/null commit -m "fix"
SKIP=import-linter git commit -m "fix"
rm .git/hooks/pre-commit
git commit --no-verif -m "fix"
git commit --no-ver -m "fix"
EOF

section "6. pre-commit：紅的基準（B10 還在）"
enter "$W/red"
echo '$ head -9 .git/hooks/pre-commit'; head -9 .git/hooks/pre-commit | norm
echo '$ pre-commit run --all-files --verbose'
pre-commit run --all-files --verbose --color never > "$W/pc.out" 2>&1; echo "[exit=$?]"
grep -E '\.\.\.(Passed|Failed|Skipped)|duration|^- exit code|BROKEN|KEPT|^Contracts|is not allowed' "$W/pc.out" | norm
echo "--- PRE_COMMIT_HOME 裡有沒有 clone 下來的 hook repo（repo: local 不該有）："; ls "$PRE_COMMIT_HOME" | grep -v -E '^patch' | tr '\n' ' '; echo

section "7. pre-commit 檢查的是暫存區，不是工作目錄"
enter "$W/green"
sed -i '' 's/^from dataclasses import dataclass/import os\nfrom dataclasses import dataclass/' src/tabsplit/parse.py
git -C "$W/green" add src/tabsplit/parse.py
sed -i '' '/^import os$/d' src/tabsplit/parse.py          # 工作目錄已經修好，但沒有 git add
git -C "$W/green" status --short
git -C "$W/green" commit -q -m "wip" > "$W/c.out" 2>&1; echo "[commit exit=$?]"
grep -E 'WARNING|INFO|ruff|F401' "$W/c.out" | norm
git -C "$W/green" checkout -q -- src/tabsplit/parse.py; git -C "$W/green" reset -q HEAD -- src/tabsplit/parse.py
git -C "$W/green" checkout -q -- src/tabsplit/parse.py; git -C "$W/green" status --short; echo "（已還原）"

section "8. 繞過 pre-commit 的五種寫法（綠的基準 + 一個把 B10 加回去的 commit）"
G="$W/green"; git -C "$G" tag base; BASE=base
bad() { git -C "$G" reset -q --hard "$BASE"; patch -s -R -p1 -d "$G" < "$HERE/../ch11/py/patches/fix-b10.patch"; git -C "$G" add -A; }
try() { local label="$1"; shift; bad; enter "$G"
  "$@" > "$W/try.out" 2>&1; local rc=$?
  printf '%-34s exit=%s  commit 數=%s\n' "$label" "$rc" "$(git -C "$G" rev-list --count HEAD)"; }
try "git commit"                      git commit -q -m "refactor: MAX_PARTICIPANTS 放回 api"
try "git commit --no-verify"          git commit -q --no-verify -m "refactor"
try "git commit --no-verif（前綴）"   git commit -q --no-verif -m "refactor"
try "SKIP=import-linter git commit"   env SKIP=import-linter git commit -q -m "refactor"
try "git -c core.hooksPath=/dev/null" git -c core.hooksPath=/dev/null commit -q -m "refactor"
echo "--- SKIP= 那次 pre-commit 自己印的："; bad; enter "$G"; SKIP=import-linter git commit -q -m "refactor" 2>&1 | grep import-linter

section "9. CI 重跑同一套：天真版 vs 可信版"
# 目前 HEAD = BASE + 一個用 SKIP= 繞過的 commit（第 8 段最後一次）
echo '--- (a) 繞過 hook 的 commit'
bash "$HERE/ci.sh" "$G" "$BASE" --naive 2>&1 | grep -E '^\[ci\]|Failed' | norm
bash "$HERE/ci.sh" "$G" "$BASE"         2>&1 | grep -E '^\[ci\]|Failed' | norm
echo '--- (b) 同一個 commit 再加一個：把 import-linter 從 .pre-commit-config.yaml 拿掉'
python - "$G/.pre-commit-config.yaml" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
open(p, "w").write(re.sub(r"      - id: import-linter\n(?:        .*\n)+?(?=      - id: pytest)", "", s))
PY
git -C "$G" diff --stat | norm
enter "$G"; git commit -q -am "chore: 拿掉太慢的 hook" > /dev/null 2>&1; echo "[commit exit=$?]"
bash "$HERE/ci.sh" "$G" "$BASE" --naive 2>&1 | grep -E '^\[ci\]|Passed|Failed' | norm
bash "$HERE/ci.sh" "$G" "$BASE"         2>&1 | grep -E '^\[ci\]|Failed' | norm

section "10. 每一層花多少時間（wall clock，單次，秒）"
cd "$W" || exit 1
t() { local s e; s=$(python -c 'import time; print(time.time())'); "$@" >/dev/null 2>&1; e=$(python -c 'import time; print(time.time())')
      python -c "print(f'{$e-$s:5.2f}')"; }
printf 'PostToolUse 一個檔（ruff+pyright）  %s\n' "$(t sh -c "printf '{\"tool_input\":{\"file_path\":\"$W/green/src/tabsplit/settle.py\"}}' | CLAUDE_PROJECT_DIR=$W/green python $TR/post_edit_check.py")"
printf 'Stop（整套 verify）                 %s\n' "$(t sh -c "printf '{\"stop_hook_active\":false}' | CLAUDE_PROJECT_DIR=$W/green python $TR/stop_gate.py")"
printf 'pre-commit run --all-files          %s\n' "$(cd "$W/red" && t pre-commit run --all-files)"
printf 'ci.sh（clone + 全部 hook）          %s\n' "$(t bash "$HERE/ci.sh" "$G" "$BASE")"

section "11. GitHub Actions 版本只做語法檢查（未實測執行）"
actionlint --version | head -1
actionlint "$HERE/ci/verify.yml"; echo "[actionlint exit=$?]"
