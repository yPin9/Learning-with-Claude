#!/usr/bin/env bash
# 練習 B 起始檔：Ch 12 的 verify.sh，目前只有 ruff 和 pytest 兩層。
# 用法：bash scripts/verify.sh <專案目錄> [--all] [--only <層>] [--trusted <設定目錄>]
# 結束碼：0 = 全部通過；1 = 有一層沒過；2 = 用法錯誤；3 = 某一層沒辦法檢查（工具壞了、網路不通）。
# TODO：
#   1. 補上 pyright、import-linter、semgrep、依賴檢查（scripts/check_deps.py）各一層，每層明確指定設定檔
#   2. 每個沒過的層，印一行「[verify] 修法（層名）：...」告訴 agent 下一步
#   3. --only：只跑指定的那一層（給 pre-commit 用）
#   4. --trusted DIR：用 DIR 裡的設定檔蓋掉工作區那一份再檢查（給 Stop hook 用）
set -u
[ $# -ge 1 ] || { echo "usage: verify.sh <dir> [--all] [--only <layer>] [--trusted <dir>]" >&2; exit 2; }
ROOT="$1"; shift; MODE=""; ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in --all) MODE=--all;; --only) ONLY="$2"; shift;;
    --trusted) echo "verify: --trusted 還沒實作" >&2; exit 2;;
    *) echo "verify: 不認得的參數 $1" >&2; exit 2;; esac; shift
done
cd "$ROOT" || exit 2
LOG="$(mktemp -d)"; trap 'rm -rf "$LOG"' EXIT
TIMEFORMAT=%R
failed=""; total=0

layer() {                              # layer <層> <名稱> <指令...>
  local tier="$1" name="$2"; shift 2
  [ -z "$ONLY" ] || [ "$ONLY" = "$name" ] || return 0
  { time "$@" >"$LOG/$name" 2>&1; } 2>"$LOG/$name.t"
  local rc=$? secs; secs="$(tail -1 "$LOG/$name.t")"
  total="$(python -c "print(round($total + $secs, 2))")"
  if [ $rc -eq 0 ]; then
    printf '[verify] %-3s %-8s PASS  %5ss\n' "$tier" "$name" "$secs"
    [ "$name" != pytest ] || tail -1 "$LOG/$name" | sed 's/^/    /'   # 讓人看得到跑了幾個測試
  else
    printf '[verify] %-3s %-8s FAIL  %5ss  (exit %d)\n' "$tier" "$name" "$secs" "$rc"
    tail -15 "$LOG/$name" | sed 's/^/    /'
    [ -n "$failed" ] || failed="$name"
    [ "$MODE" = "--all" ] || return 1
  fi
}

run_all() {
  layer L1 ruff   ruff check --no-cache --output-format concise src tests || return
  layer L2 pytest python -m pytest -q -p no:cacheprovider      || return
}
run_all
if [ -z "$failed" ]; then
  echo "[verify] 結果：PASS；合計 ${total}s"; exit 0
else
  echo "[verify] 結果：FAIL（第一個失敗：${failed}）；合計 ${total}s"; exit 1
fi
