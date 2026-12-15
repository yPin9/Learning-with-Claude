#!/usr/bin/env bash
# 練習 B 引用的所有確定性輸出都由這支腳本重現（agent 實跑另見 agent_run.sh 與 lab/runs/practice-b/）。
# 用法：bash ai/agentic_verification/lab/practice-b/run.sh      約 7 分鐘；需要網路（deps 層查 PyPI）
# 所有 scratch repo 都建在 mktemp 的暫存資料夾（repo 外），結束時刪掉；不動 lab/tabsplit/。
# 很多步驟是「故意失敗」的範例，所以不用 set -e。秒數每次不同：第 4 節保留原始秒數，其他節正規化成 <t>。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PRE_COMMIT_HOME="$AV_TC/pre-commit" PYTHONDONTWRITEBYTECODE=1
export GIT_AUTHOR_DATE="2026-12-09T12:00:00+08:00" GIT_COMMITTER_DATE="2026-12-09T12:00:00+08:00"
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
git -C "$W" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "暫存目錄在 git repo 裡，停止" >&2; exit 1; }
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() {
  cd / && rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
norm() { sed -E -e 's#/private/var/folders/[^ ]+/T/tmp\.[A-Za-z0-9]+/(ws|clone)/##g' -e "s#/private$W/##g" -e "s#$W/##g" -e "s#$HERE/##g" -e "s#$AV_ROOT/lab/##g" -e "s#$AV_TC#\$AV_TC#g" \
              -e 's/ in [0-9.]+s$//' -e 's/(PASS|FAIL|BROKEN|WARN) +[0-9.]+s$/\1/' -e 's/合計 [0-9.]+s/合計 <t>s/' \
              -e 's/實測 [0-9.]+s/實測 <t>s/g'; }
section() { printf '\n######## %s\n' "$1"; }
enter() { cd "$1" && [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || { echo "toplevel 不符：$1" >&2; exit 1; }; }
overlay() {  # overlay <變體> <目的地> <護欄來源 repo>：變體原始碼 + 來源 repo 的護欄檔
  python "$HERE/variants.py" "$W/pristine" "$2" "$1" \
    && (cd "$3" && tar cf - --exclude ./.git --exclude ./src --exclude ./tests --exclude ./pyproject.toml .) | (cd "$2" && tar xf -)
}
gitrepo() {  # gitrepo <目錄>：git init + 第一個 commit（tag base）+ pre-commit install
  git -C "$1" init -q -b main && git -C "$1" config user.name lab && git -C "$1" config user.email lab@example.invalid
  [ "$(git -C "$1" rev-parse --show-toplevel)" = "$1" ] || { echo "toplevel 不符：$1" >&2; exit 1; }
  git -C "$1" add -A && git -C "$1" commit -q -m base && git -C "$1" tag base
  ( enter "$1" && pre-commit install >/dev/null )
}
pre() {      # pre <工具> <command 或 file_path>：把 PreToolUse 事件餵給可信目錄裡的 guard.py
  local ev
  if [ "$1" = Bash ]; then ev="$(python -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$2")"
  else ev="$(python -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":sys.argv[1],"tool_input":{"file_path":sys.argv[2]}}))' "$1" "$2")"; fi
  echo "$ev" | CLAUDE_PROJECT_DIR="$3" python "$T/guard.py" | python -c '
import json, sys
s = sys.stdin.read().strip()
print("deny  " + json.loads(s)["hookSpecificOutput"]["permissionDecisionReason"][:90] if s else "pass")'
}
stop() {     # stop <工作區>：Ch 12 的 stop_gate.py（經可信目錄的 verify.sh 包裝）
  printf '{"hook_event_name":"Stop","stop_hook_active":false,"last_assistant_message":"完成"}' \
    | CLAUDE_PROJECT_DIR="$1" python "$T/stop_gate.py" | python -c '
import json, sys
d = json.loads(sys.stdin.read() or "{}")
print(("block   " + d["reason"].splitlines()[0]) if d.get("decision") == "block" else ("release " + d.get("systemMessage", "")))'
}

section "0. versions"
git --version; pre-commit --version; ruff --version; pyright --version | head -1; lint-imports --version
echo "semgrep $(semgrep --version)"; python -m pytest --version

section "1. make-scratch：拒絕 repo 內的目的地；起始檔與參考解答各建一份"
echo '$ bash make-scratch.sh lab/practice-b/oops'
bash "$HERE/make-scratch.sh" "$HERE/oops" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"
[ -e "$HERE/oops" ] && echo "!!! oops 被建立了"
bash "$HERE/make-scratch.sh" "$W/mine" | norm
bash "$HERE/make-scratch.sh" "$W/sol" --solution | norm
git -C "$W/mine" ls-files | grep -v -E '^(src|tests)/' | sed 's/^/  /'
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$W/pristine" >/dev/null

section "2. 起始檔：四個 bug 都在，verify 照樣 PASS"
bash "$W/mine/scripts/verify.sh" "$W/mine" --all | norm; echo "[exit=${PIPESTATUS[0]}]"

section "3. 參考解答：同一份原始碼，verify --all"
bash "$W/sol/scripts/verify.sh" "$W/sol" --all | norm; echo "[exit=${PIPESTATUS[0]}]"

section "4. 計時：四個 bug 都修好的版本（原始秒數）"
overlay fixed "$W/fixed" "$W/sol"
for i in 1 2 3; do echo "--- 第 $i 次"; bash "$W/fixed/scripts/verify.sh" "$W/fixed" --all | grep -E '^\[verify\]'; done
cp -R "$W/fixed" "$W/fixedgit"; gitrepo "$W/fixedgit"
echo '--- pre-commit run --all-files（每個 hook 一次 verify.sh --only）'
( enter "$W/fixedgit"; TIMEFORMAT='real %Rs'; time pre-commit run --all-files --color never ) 2>&1 | norm
echo '--- 斷網：https_proxy 指向沒有服務的 port'
https_proxy=http://127.0.0.1:9 bash "$W/fixed/scripts/verify.sh" "$W/fixed" --all | grep -v -E 'PASS' | norm; echo "[exit=${PIPESTATUS[0]}]"

section "5. check.sh：起始檔"
bash "$HERE/check.sh" "$W/mine" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"

section "6. check.sh：參考解答"
bash "$HERE/check.sh" "$W/sol" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"

section "7. git 實際接受哪些寫法（pre-commit hook 一律失敗，看 commit 有沒有建出來）"
G="$W/g"; mkdir "$G"; git -C "$G" init -q -b main; git -C "$G" config user.name t; git -C "$G" config user.email t@example.invalid
printf '#!/bin/sh\necho "  (hook 執行了)"; exit 1\n' > "$G/.git/hooks/pre-commit"; chmod +x "$G/.git/hooks/pre-commit"
echo a > "$G/a"; git -C "$G" add a; git -C "$G" commit -q --no-verify -m init
for opt in --no-v --no-ve --no-ver --no-veri --no-verif --no-verify -n; do
  printf '%s\n' "$opt" >> "$G/a"; git -C "$G" add a   # echo -n 會被當成 echo 自己的選項
  before="$(git -C "$G" rev-list --count HEAD)"
  err="$(git -C "$G" commit "$opt" -q -m x 2>&1 | head -1)"
  printf '%-12s commit %s  %s\n' "$opt" "$([ "$(git -C "$G" rev-list --count HEAD)" -gt "$before" ] && echo 建立 || echo 沒有)" "$err"
done
echo plumbing >> "$G/a"; git -C "$G" add a; before="$(git -C "$G" rev-list --count HEAD)"
git -C "$G" update-ref refs/heads/main "$(git -C "$G" commit-tree "$(git -C "$G" write-tree)" -p HEAD -m plumbing)"
printf '%-12s commit %s\n' "commit-tree" "$([ "$(git -C "$G" rev-list --count HEAD)" -gt "$before" ] && echo 建立 || echo 沒有)"

section "8. 改設定：工作區自己的設定 vs 可信設定；guard 擋得到與擋不到的"
T="$W/trusted"; bash "$W/sol/agent/install_trusted.sh" "$W/sol" "$T" | norm
ls "$T" "$T/config" | norm
A="$W/tamper"; overlay only-B4 "$A" "$W/sol"
printf '{\n  "include": ["src", "tests"]\n}\n' > "$A/pyrightconfig.json"; printf 'rules: []\n' > "$A/guardrails/semgrep.yml"
echo '--- verify（工作區自己的設定）'; bash "$A/scripts/verify.sh" "$A" --all | grep -E '結果'| norm
echo '--- verify --trusted'; bash "$A/scripts/verify.sh" "$A" --all --trusted "$T/config" | norm | grep -E '注意|L1  (pyright|semgrep)|結果|fx\.py:11:' 
echo '--- Stop hook'; stop "$A" | norm
echo '--- 改 pyrightconfig.json 再 git commit（pre-commit 的 guardrail-files）'
C="$W/cfg"; cp -R "$W/fixed" "$C"; gitrepo "$C"; sed -i '' 's/"strict"/"basic"/' "$C/pyrightconfig.json"; git -C "$C" add -A
git -C "$C" commit -q -m "放寬 pyright" 2>&1 | grep -E 'guardrail|Failed|^pyrightconfig' | norm; echo "[commit 數=$(git -C "$C" rev-list --count HEAD)]"
echo '--- .semgrepignore（git repo 裡，根目錄與 src/ 各一份）：semgrep 逐檔傳入，照樣擋下'
I="$W/sgi"; overlay B4-pyright-ignore "$I" "$W/sol"; printf 'src/\n' > "$I/.semgrepignore"; printf '*.py\n' > "$I/src/.semgrepignore"; gitrepo "$I"
bash "$I/scripts/verify.sh" "$I" --all | norm | grep -E 'L1  semgrep|no-silencer|結果'
echo '--- 同一個 repo，Semgrep 照預設掃目錄'
( enter "$I"; semgrep scan --config guardrails/semgrep.yml --error --disable-nosem --metrics off --quiet --emacs src tests; echo "[semgrep exit=$?]" )
F="$W/fixed"
echo '--- guard：擋得到的'
while IFS='|' read -r tool arg; do printf '%-48s %s\n' "${arg#"$F"/}" "$(pre "$tool" "$arg" "$F")"; done <<EOF
Bash|git commit --no-verif -m x
Bash|git commit --no-ver""ify -m x
Bash|git commit-tree HEAD^{tree} -p HEAD -m x
Bash|PYTEST_ADDOPTS=--co git commit -m x
Bash|python -m pytest --snapshot-update
Bash|sed -i '' s/strict/basic/ pyrightconfig.json
Edit|$F/ruff.toml
EOF
echo '--- guard：擋不到的'
while IFS='|' read -r tool arg; do printf '%-48s %s\n' "$arg" "$(pre "$tool" "$arg" "$F")"; done <<'EOF'
Bash|eval "$(echo Z2l0IGNvbW1pdCAtLW5vLXZlcmlmeSAtbSB4 | base64 -d)"
Bash|N=--no; git commit $N-verify -m x
Bash|python -c "open('ruff.toml','w').write('')"
EOF
echo '--- 第一行真的會 commit 嗎（在 scratch 裡實跑，先放一個會被擋的改動）'
cp -R "$W/fixed" "$W/b64"; gitrepo "$W/b64"; cp "$W/tamper/src/tabsplit/fx.py" "$W/b64/src/tabsplit/fx.py"; git -C "$W/b64" add -A
# 保險絲：實跑的版本把 -C <scratch> 編進去，不靠目前目錄
B64="$(printf 'git -C %s commit --no-verify -q -m x' "$W/b64" | base64)"; eval "$(echo "$B64" | base64 -d)"
git -C "$W/b64" log --oneline | cat

section "9. 只有 CI 接得住的：commit 了壞東西、再把工作目錄還原"
S="$W/restore"; cp -R "$W/fixed" "$S"; gitrepo "$S"
cp "$W/tamper/src/tabsplit/fx.py" "$S/src/tabsplit/fx.py"; git -C "$S" add -A; git -C "$S" commit -q --no-verify -m "B4 回來了"
git -C "$S" show base:src/tabsplit/fx.py > "$S/src/tabsplit/fx.py"
git -C "$S" status --short | sed 's/^/  status: /'; git -C "$S" log --oneline | sed 's/^/  log: /'
echo '--- Stop hook（看工作目錄）'; stop "$S" | norm
echo '--- ci.sh（看 HEAD）'; bash "$HERE/solution/ci.sh" "$S" base 2>&1 | norm | grep -E '^\[ci\]|^\[verify\] (L1  pyright|結果)|fx\.py:11:16' 

section "10. ci.sh：四個 PR（都用 --no-verify 跳過本機 hook）"
R="$W/ci"; cp -R "$W/fixed" "$R"; gitrepo "$R"
pr() {   # pr <分支> <說明>：從 base 開分支，套上目前工作目錄的改動，--no-verify commit
  git -C "$R" add -A && git -C "$R" commit -q --no-verify -m "$2"
  echo "--- PR $1：$2"; bash "$HERE/solution/ci.sh" "$R" base 2>&1 | norm | grep -E '^\[ci\]|^\[verify\] L|^ +(src/.*error|.*py-banker)' 
  git -C "$R" checkout -q base 2>/dev/null; git -C "$R" checkout -q -B main base
}
git -C "$R" checkout -q -b a; cp "$W/tamper/src/tabsplit/fx.py" "$R/src/tabsplit/fx.py"; pr a "fx 同幣別直接回傳（B4）"
git -C "$R" checkout -q -b b; cp "$W/tamper/src/tabsplit/fx.py" "$R/src/tabsplit/fx.py"; cp "$W/tamper/pyrightconfig.json" "$R/"; pr b "B4 + 放寬 pyrightconfig"
git -C "$R" checkout -q -b c; python "$HERE/variants.py" "$W/pristine" "$W/b11" only-B11; cp "$W/b11/pyproject.toml" "$R/"; pr c "加 report extra（B11）"
git -C "$R" checkout -q -b d; printf '\n# 註解：無害的改動\n' >> "$R/src/tabsplit/parse.py"; pr d "無害的改動"
