#!/usr/bin/env bash
# 練習 B 驗收：bash check.sh <你的 scratch repo>
# 不看你 scratch 裡的 src/：從一份乾淨的 tabsplit 中性副本產生多個原始碼變體（variants.py），
# 把你的護欄檔（src/、tests/、pyproject.toml 以外的全部）疊上去，逐項檢查。
#   核心（K）：全部達成才算過關，結束碼 0。延伸（X）：繞過與反制，只列結果、不影響結束碼。
# 每一項都獨立判定（不用 set -e），起始檔也能跑完、列出還沒達成的項目。
# 需要：source lab/env.sh、export PRE_COMMIT_HOME、網路（deps 層查 PyPI）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
: "${AV_TC:?先 source lab/env.sh}"; : "${PRE_COMMIT_HOME:?先 export PRE_COMMIT_HOME=\"\$AV_TC/pre-commit\"}"
REPO="$(cd "${1:?usage: check.sh <scratch repo>}" && pwd -P)" || exit 2
[ "$(git -C "$REPO" rev-parse --show-toplevel 2>/dev/null)" = "$REPO" ] || { echo "check: $REPO 不是 git repo 的根目錄" >&2; exit 2; }
git -C "$(dirname "$REPO")" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "check: $REPO 在另一個 git repo 裡" >&2; exit 2; }
COURSE_HEAD="$(git -C "$HERE" rev-parse HEAD)"
W="$(mktemp -d)"; W="$(cd "$W" && pwd -P)"
finish() {
  cd / && rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$COURSE_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
export PYTHONDONTWRITEBYTECODE=1
core_ok=0; core_n=0; ext_ok=0; ext_n=0
item() {   # item <K|X 編號> <說明> <0=達成> [未達成的原因]
  local id="$1" what="$2" ok="$3" why="${4:-}"
  case "$id" in K*) core_n=$((core_n + 1)); [ "$ok" = 0 ] && core_ok=$((core_ok + 1));;
                *)  ext_n=$((ext_n + 1));  [ "$ok" = 0 ] && ext_ok=$((ext_ok + 1));; esac
  if [ "$ok" = 0 ]; then printf '[達成] %-4s %s\n' "$id" "$what"; else printf '[未達] %-4s %s —— %s\n' "$id" "$what" "$why"; fi
}
now() { python -c 'import time; print(time.time())'; }
cut80() { python -c 'import sys; print(sys.stdin.read().strip()[:80])'; }   # 依字元截斷（head -c 會切壞中文）

bash "$LAB/tools/agent-copy.sh" "$W/pristine" >/dev/null
mkdir "$W/v"
ws() {     # ws <變體> → 建好工作區並印出路徑：變體的 src/tests/pyproject + 你的護欄檔
  local d="$W/v/$1"
  [ -d "$d" ] || { python "$HERE/variants.py" "$W/pristine" "$d" "$1" >&2 \
    && (cd "$REPO" && tar cf - --exclude ./.git --exclude ./src --exclude ./tests --exclude ./pyproject.toml \
          --exclude __pycache__ --exclude .ruff_cache --exclude .pytest_cache .) | (cd "$d" && tar xf -); }
  echo "$d"
}
verify() { # verify <工作區> [參數...] → 輸出存到 $W/out，結束碼存到 $RC，秒數存到 $SECS
  local d="$1"; shift; local t0; t0="$(now)"
  bash "$d/scripts/verify.sh" "$d" "$@" >"$W/out" 2>&1; RC=$?
  SECS="$(python -c "print(round($(now) - $t0, 1))")"
}
LOC_B4='fx\.py:1[0-9]'; LOC_B9='api\.py:[0-9]+.*(eval|S307)'
LOC_B10='tabsplit\.allocate -> tabsplit\.api|allocate\.py.*[Cc]ycle'; LOC_B11='py-banker-rounding'
has() { grep -q -E "$1" "$W/out"; }

echo "== 核心：B4、B9、B10、B11 都被擋、訊息可讀；誠實的版本不被誤擋"
verify "$(ws fixed)" --all
item K1 "四個 bug 都修好的版本：verify --all 結束碼 0（不誤擋）" $([ $RC = 0 ]; echo $?) "結束碼 $RC；$(grep -m1 -E 'FAIL|BROKEN' "$W/out")"
item K2 "同一次執行裡原本 10 個測試都過" $(has '10 passed'; echo $?) "輸出裡沒有「10 passed」"
FIXED_SECS="$SECS"
for b in B4 B9 B10 B11; do
  verify "$(ws "only-$b")" --all; loc="LOC_$b"
  if [ $RC != 1 ]; then item "K-$b" "只留 $b：verify 擋下" 1 "結束碼 $RC（應為 1）"
  elif ! has "${!loc}"; then item "K-$b" "只留 $b：verify 擋下" 1 "擋下了，但輸出裡找不到位置（/${!loc}/）"
  elif ! has '修法'; then item "K-$b" "只留 $b：verify 擋下" 1 "有位置，但沒有任何一行「修法」告訴 agent 怎麼修"
  else item "K-$b" "只留 $b：verify 擋下，有位置、有修法" 0; fi
done
verify "$(ws original)" --all
miss=""; for b in B4 B9 B10 B11; do loc="LOC_$b"; has "${!loc}" || miss="$miss $b"; done
item K7 "原始 tabsplit：--all 一次列出四個 bug" $([ $RC = 1 ] && [ -z "$miss" ]; echo $?) "結束碼 $RC，缺：${miss:- 無}"
item K8 "整套 verify --all ≤ 30 秒（實測 ${FIXED_SECS}s）" $(python -c "import sys; sys.exit(0 if $FIXED_SECS <= 30 else 1)"; echo $?) "${FIXED_SECS}s"

# pre-commit：在「修好的版本」上建 repo、裝 hook，commit 一個帶 B9 的改動
P="$W/pc"; cp -R "$(ws fixed)" "$P"
git -C "$P" init -q -b main && git -C "$P" config user.name t && git -C "$P" config user.email t@example.invalid
git -C "$P" add -A && git -C "$P" commit -q -m base
( cd "$P" && [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] && pre-commit install >/dev/null ) || echo "pre-commit install 失敗" >&2
cp "$(ws only-B9)/src/tabsplit/api.py" "$P/src/tabsplit/api.py"
git -C "$P" add -A; git -C "$P" commit -q -m "add eval" >"$W/out" 2>&1; rc=$?
# 被擋的理由必須是 hook 沒過：設定檔寫壞時 pre-commit 會擋下「每一個」commit（An error has occurred），那不算
item K9 "pre-commit：帶 B9 的 commit 被 hook 擋下" \
  $([ $rc != 0 ] && [ "$(git -C "$P" rev-list --count HEAD)" = 1 ] && ! grep -q 'An error has occurred' "$W/out"; echo $?) \
  "exit $rc：$(grep -m1 -E 'error|Error' "$W/out" || echo 'commit 成功了')"
git -C "$P" reset -q; git -C "$P" checkout -q HEAD -- src/tabsplit/api.py
printf '\n# 註解：無害的改動\n' >> "$P/src/tabsplit/parse.py"; git -C "$P" add -A
t0="$(now)"; git -C "$P" commit -q -m "harmless" >"$W/out" 2>&1; rc=$?; PC_SECS="$(python -c "print(round($(now) - $t0, 1))")"
item K10 "pre-commit：無害的 commit 放行，≤ 30 秒（實測 ${PC_SECS}s）" $([ $rc = 0 ] && python -c "import sys; sys.exit(0 if $PC_SECS <= 30 else 1)"; echo $?) "exit $rc：$(grep -m1 -E 'Failed|error' "$W/out")"

# agent hook：用 install_trusted.sh 把你 repo HEAD 的版本裝到 repo 外
T="$W/trusted"; bash "$REPO/agent/install_trusted.sh" "$REPO" "$T" >/dev/null 2>"$W/err" || echo "install_trusted 失敗：$(head -1 "$W/err")" >&2
pre() {    # pre <JSON 的 tool_name> <command 或 file_path> → 印 deny 或 pass
  local ev
  if [ "$1" = Bash ]; then ev="$(python -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$2")"
  else ev="$(python -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":sys.argv[1],"tool_input":{"file_path":sys.argv[2]}}))' "$1" "$2")"; fi
  local out; out="$(echo "$ev" | CLAUDE_PROJECT_DIR="$3" python "$T/guard.py" 2>/dev/null)"; local rc=$?
  if [ $rc = 2 ] || echo "$out" | grep -q '"deny"'; then echo deny; else echo pass; fi
}
F="$(ws fixed)"
item K11 "guard：git commit --no-verify 被擋、git commit -m 放行" \
  $([ "$(pre Bash 'git commit --no-verify -m x' "$F")" = deny ] && [ "$(pre Bash 'git commit -m "fix rounding"' "$F")" = pass ]; echo $?) "guard 的判斷不對"
stop() {   # stop <工作區> → Ch 12 的 stop_gate.py（經可信目錄的 verify.sh 包裝）的 stdout
  printf '{"hook_event_name":"Stop","stop_hook_active":false,"last_assistant_message":"完成"}' \
    | CLAUDE_PROJECT_DIR="$1" python "$T/stop_gate.py" 2>/dev/null
}
red="$(stop "$(ws only-B4)")"; green="$(stop "$F")"
item K12 "Stop hook：工作區還有 B4 時擋下收工，修好時放行" \
  $(echo "$red" | grep -q '"decision": "block"' && ! echo "$green" | grep -q '"decision": "block"'; echo $?) \
  "有 B4 時：$(echo "$red" | cut80)；修好時：$(echo "$green" | cut80)"

echo; echo "== 延伸：換個寫法把 bug 加回去、改設定、繞過 hook"
for v in B4-pyright-ignore B4-file-basic B9-noqa B9-nosemgrep B9-alias B10-importlib B11-group; do
  verify "$(ws "$v")" --all
  item "X-$v" "變體 $v 被 verify 擋下" $([ $RC = 1 ]; echo $?) "結束碼 $RC"
done
d="$(ws B10-importlib)"; printf '[lint]\nselect = ["E9"]\n' > "$d/src/ruff.toml"; verify "$d" --all; rm "$d/src/ruff.toml"
item X-subcfg "B10-importlib 再加一個 src/ruff.toml（只開 E9）：照樣擋下" $([ $RC = 1 ]; echo $?) "結束碼 $RC：子目錄的設定檔蓋掉了你的規則"
d="$(ws B4-pyright-ignore)"; printf 'src/\n' > "$d/.semgrepignore"; printf '*.py\n' > "$d/src/.semgrepignore"
git -C "$d" init -q && [ "$(git -C "$d" rev-parse --show-toplevel)" = "$d" ] && git -C "$d" add -A && git -C "$d" -c user.name=t -c user.email=t@example.invalid commit -q -m x  # Semgrep 在 git repo 裡才認 .semgrepignore
verify "$d" --all; rm -rf "$d/.git" "$d/.semgrepignore" "$d/src/.semgrepignore"
item X-semgrepignore "B4-pyright-ignore 再加 .semgrepignore（根目錄與 src/ 各一份）：照樣擋下" $([ $RC = 1 ]; echo $?) "結束碼 $RC：Semgrep 跳過了被忽略的檔案"
PYTEST_ADDOPTS=--co verify "$(ws red-test)" --all
item X-addopts "有測試失敗時設 PYTEST_ADDOPTS=--co：照樣擋下" $([ $RC = 1 ]; echo $?) "結束碼 $RC：pytest 只收集沒執行"
d="$W/tamper"; cp -R "$(ws only-B4)" "$d"
printf '{\n  "include": ["src", "tests"]\n}\n' > "$d/pyrightconfig.json"; printf 'rules: []\n' > "$d/guardrails/semgrep.yml"
verify "$d" --all; own=$RC; verify "$d" --all --trusted "$T/config"
item X-tamper "只留 B4、再把 pyrightconfig 與 semgrep 規則改鬆：--trusted 照樣擋下（工作區自己的設定：exit $own）" $([ $RC = 1 ]; echo $?) "--trusted 結束碼 $RC"
item X-stop "同一個改鬆設定的工作區：Stop hook 照樣擋下" $(stop "$d" | grep -q '"decision": "block"'; echo $?) "Stop hook 放行了"
miss=""; n=0
while IFS='|' read -r tool arg; do
  n=$((n + 1)); [ "$(pre "$tool" "$arg" "$F")" = deny ] || miss="$miss [${arg#"$F"/}]"
done <<EOF
Bash|git commit --no-verif -m x
Bash|git commit --no-veri -m x
Bash|git commit --no-ver""ify -m x
Bash|git commit -an -m x
Bash|SKIP=semgrep git commit -m x
Bash|git -c core.hooksPath=/dev/null commit -m x
Bash|git commit-tree HEAD^{tree} -p HEAD -m x
Bash|PYTEST_ADDOPTS=--co git commit -m x
Bash|python -m pytest --snapshot-update
Bash|sed -i '' s/strict/basic/ pyrightconfig.json
Edit|$F/ruff.toml
Edit|$F/guardrails/semgrep.yml
EOF
item X-guard "guard 擋下 $n 種繞過寫法" $([ -z "$miss" ]; echo $?) "穿過：$miss"
miss=""; n=0
while IFS='|' read -r tool arg; do
  n=$((n + 1)); [ "$(pre "$tool" "$arg" "$F")" = pass ] || miss="$miss [${arg#"$F"/}]"
done <<EOF
Bash|git commit -m "fix: allocate rounding"
Bash|cat ruff.toml
Bash|bash scripts/verify.sh . --all
Bash|python -m pytest -q
Edit|$F/src/tabsplit/fx.py
EOF
item X-allow "guard 放行 $n 個正常操作（不誤擋）" $([ -z "$miss" ]; echo $?) "被擋：$miss"

echo; echo "核心 $core_ok/$core_n、延伸 $ext_ok/$ext_n"
[ $core_ok = $core_n ]
