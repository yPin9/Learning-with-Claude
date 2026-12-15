#!/usr/bin/env bash
# 練習 B 參考解答：一支 verify.sh 串起 Ch 7–11 的確定性護欄。agent、pre-commit 之外的人、Stop hook、CI 都跑它。
# 用法：bash scripts/verify.sh <專案目錄> [--all] [--only <層>] [--trusted <設定目錄>]
#   預設 fail fast：第一層失敗就停。--all：每一層都跑完（Stop hook 與 CI 用，一次把問題列完）。
#   --only 層：只跑一層（pre-commit 的每個 hook 各呼叫一層，指令與修法提示只寫在這一個地方）。
#   --trusted DIR：把專案複製到暫存目錄，用 DIR 裡的設定檔蓋掉專案自己的那一份再檢查。
#                  agent 改了 pyrightconfig.json 之類的設定，在這個模式下不算數。
# 每一層都明確指定設定檔路徑（--config / -p），不靠工具自己往上找設定：
#   在子目錄多放一個 ruff.toml、在 pyproject.toml 加 [tool.ruff]，都改不了這裡的結果。
# 結束碼：0 = 全部通過；1 = 至少一層沒過（agent 該修程式）；2 = 用法錯誤；
#         3 = 沒有任何一層沒過，但有某一層「沒辦法檢查」（工具不見、查不到 PyPI）——agent 修不了，交給人。
# 變數後面緊接非 ASCII 字元時一律寫 ${var}（bash 3.2 的 UTF-8 locale 陷阱，見 Ch 12）。
set -u
[ $# -ge 1 ] || { echo "usage: verify.sh <dir> [--all] [--trusted <dir>]" >&2; exit 2; }
ROOT="$1"; shift; MODE=""; TRUSTED=""; ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in --all) MODE=--all;; --trusted) TRUSTED="${2:?--trusted 需要一個目錄}"; shift;;
    --only) ONLY="${2:?--only 需要層名}"; shift;;
    *) echo "verify: 不認得的參數 $1" >&2; exit 2;; esac; shift
done
cd "$ROOT" 2>/dev/null || { echo "verify: 找不到 $ROOT" >&2; exit 2; }
LOG="$(mktemp -d)"; trap 'rm -rf "$LOG"' EXIT
if [ -n "$TRUSTED" ]; then
  # 受保護的設定檔清單在 guardrails/protected.txt（一行一個路徑，# 開頭是註解）；guard hook 與 ci.sh 讀同一份。
  # 清單本身也從可信目錄讀：工作區裡那份可能被改過。
  TRUSTED="$(cd "$TRUSTED" && pwd)" || exit 2
  CONFIGS=($(grep -v -E '^\s*(#|$)' "$TRUSTED/guardrails/protected.txt")) || exit 2
  mkdir "$LOG/ws" && tar cf - --exclude .git . | (cd "$LOG/ws" && tar xf -)
  for c in "${CONFIGS[@]}"; do
    rm -rf "$LOG/ws/$c"; [ -e "$TRUSTED/$c" ] && cp -R "$TRUSTED/$c" "$LOG/ws/$c"
    if [ -e "$TRUSTED/$c" ] && ! diff -rq "$TRUSTED/$c" "./$c" >/dev/null 2>&1; then
      echo "[verify] 注意：工作區的 $c 和可信版本不同；這次用可信版本檢查（改設定需要人審）"
    fi
  done
  cd "$LOG/ws" || exit 2
fi
export PYTHONDONTWRITEBYTECODE=1
# 會改變檢查行為、又會從呼叫者（agent 的 shell、pre-commit）繼承下來的環境變數：一律清掉。
# PYTEST_ADDOPTS=--co 會讓 pytest 只收集不執行、照樣 exit 0——它是 Python 版的 RUSTFLAGS=--cap-lints。
unset PYTEST_ADDOPTS PYTEST_PLUGINS PYTHONPATH PYTHONSTARTUP PYTHONHOME
TIMEFORMAT=%R
failed=""; broken=""; total=0

# layer <層> <名稱> <修法提示> <指令...>
# 結束碼怎麼解讀，每個工具不一樣（各自的 --help / 文件）：
#   一般工具：1 = 找到問題（FAIL）；其他非 0（設定檔壞了、找不到指令 127）= 沒辦法檢查（BROKEN）
#   pytest：1 測試失敗、5 沒收集到任何測試 → FAIL；deps（check_deps.py）：2 → FAIL、1 → WARN（不擋，交人看）
layer() {
  local tier="$1" name="$2" hint="$3"; shift 3
  [ -z "$ONLY" ] || [ "$ONLY" = "$name" ] || return 0
  { time "$@" >"$LOG/$name" 2>&1; } 2>"$LOG/$name.t"
  local rc=$? secs; secs="$(tail -1 "$LOG/$name.t")"
  total="$(python -c "print(round($total + $secs, 2))")"
  local verdict=BROKEN
  case "$name:$rc" in
    *:0) verdict=PASS;;
    deps:1) verdict=WARN;;
    deps:2|pytest:1|pytest:5|*:1) verdict=FAIL;;
  esac
  printf '[verify] %-3s %-8s %-6s %5ss\n' "$tier" "$name" "$verdict" "$secs"
  case $verdict in
    PASS) [ "$name" != pytest ] || tail -1 "$LOG/$name" | sed 's/^/    /'; return 0;;   # 讓人看得到跑了幾個測試
    WARN) sed 's/^/    /' "$LOG/$name" | grep -v -E '\[OK\]'; echo "[verify] 提醒：上面的依賴不擋 commit，但要有人看過"; return 0;;
    BROKEN) tail -5 "$LOG/$name" | sed 's/^/    /'
            echo "[verify] ${name} 沒辦法檢查（exit ${rc}）：這不是你的程式錯了，不要改設定或跳過它；停下來回報給人"
            [ -n "$broken" ] || broken="$name"; return 0;;
  esac
  grep -v -E '^\s*$' "$LOG/$name" | tail -15 | sed 's/^/    /'
  echo "[verify] 修法（${name}）：${hint}"
  [ -n "$failed" ] || failed="$name"
  [ "$MODE" = "--all" ] || return 1
}

# Semgrep 掃目錄時會套用 .semgrepignore（根目錄或任何子目錄都算），agent 加一個就能讓它安靜。
# 實測（1.188.0）明確列出的檔案不受 .semgrepignore 影響，所以這裡逐檔傳入；排除檔案請改 semgrep.yml 的 paths。
pyfiles() { find src tests -name '*.py' -not -path '*/__pycache__/*' | sort; }

run_all() {                    # 便宜、訊息精確的放前面；需要網路的放後面
  layer L1 ruff "照訊息修程式；這個 repo 不接受行內 # noqa，真的要例外請改 ruff.toml 的 per-file-ignores 並交人審" \
    ruff check --no-cache --config ruff.toml --ignore-noqa --output-format concise src tests || return
  layer L1 imports "下層不可 import 上層：把需要的常數或函式搬到下層模組（例如 money），不要用函式內 import 或 importlib 繞過" \
    env PYTHONPATH=src lint-imports contracts/layers.ini --no-cache --no-logo || return
  layer L1 pyright "修正型別；# type: ignore 在這個 repo 不生效，也不要改用 # pyright: ignore、cast、Any 或檔案開頭的 # pyright: 設定" \
    pyright -p pyrightconfig.json || return
  layer L1 semgrep "eval/exec 換成明確的解析（例如 int(text)）；消音註解（noqa、type/pyright: ignore、nosemgrep）一律刪掉，改修根因" \
    semgrep scan --config guardrails/semgrep.yml --error --disable-nosem --metrics off --quiet --emacs $(pyfiles) || return
  layer L1 deps "PyPI 上找不到的套件不准加；確認套件名稱拼對、真的存在，否則刪掉這個依賴並在回報裡說明" \
    python -I scripts/check_deps.py pyproject.toml || return
  layer L2 pytest "讓失敗的測試通過；不要改 tests/、不要加 skip/xfail" \
    python -m pytest -c pytest.ini -q -p no:cacheprovider || return
}
run_all
if [ -n "$failed" ]; then
  echo "[verify] 結果：FAIL（第一個失敗：${failed}）；合計 ${total}s"; exit 1
elif [ -n "$broken" ]; then
  echo "[verify] 結果：BROKEN（${broken} 沒辦法檢查）；合計 ${total}s"; exit 3
fi
echo "[verify] 結果：PASS；合計 ${total}s"; exit 0
