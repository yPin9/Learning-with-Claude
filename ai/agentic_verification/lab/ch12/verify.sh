#!/usr/bin/env bash
# 變數後面緊接非 ASCII 字元時一律寫 ${var}：bash 3.2 在 UTF-8 locale 下會把全形括號的第一個位元組讀進變數名稱。
# inner loop 的完成檢查：agent 每改一輪就跑一次。
# 用法：bash verify.sh <專案目錄> [--all]
#   預設 fail fast：第一層失敗就停，把那一層的輸出尾巴印出來給 agent 讀。
#   --all：每一層都跑完（CI 想看完整報告時用）。
# 結束碼：0 = 全部通過，1 = 有一層失敗，2 = 用法錯誤。
set -u
[ $# -ge 1 ] || { echo "usage: verify.sh <dir> [--all]" >&2; exit 2; }
cd "$1" || exit 2
MODE="${2:-}"
LOG="$(mktemp -d)"; trap 'rm -rf "$LOG"' EXIT
TIMEFORMAT=%R                          # bash 內建 time 只印實際經過秒數
failed=""; total=0

layer() {                              # layer <層> <名稱> <指令...>
  local tier="$1" name="$2"; shift 2
  { time "$@" >"$LOG/$name" 2>&1; } 2>"$LOG/$name.t"
  local rc=$? secs; secs="$(tail -1 "$LOG/$name.t")"
  total="$(python -c "print(round($total + $secs, 2))")"
  if [ $rc -eq 0 ]; then
    printf '[verify] %-6s %-8s PASS  %5ss\n' "$tier" "$name" "$secs"
  else
    printf '[verify] %-6s %-8s FAIL  %5ss  (exit %d)\n' "$tier" "$name" "$secs" "$rc"
    echo "---- $name 輸出（最後 15 行）----"; tail -15 "$LOG/$name"; echo "----"
    [ -n "$failed" ] || failed="$tier $name"
    [ "$MODE" = "--all" ] || return 1
  fi
}

run_all() {                            # 便宜、訊息精確的放前面
  layer L1 ruff    ruff check --no-cache --output-format concise . || return
  layer L1 pyright pyright src tests                               || return
  layer L2 pytest  python -m pytest -q -p no:cacheprovider         || return
}
run_all
if [ -z "$failed" ]; then
  echo "[verify] 結果：PASS；合計 ${total}s"; exit 0
else
  echo "[verify] 結果：FAIL（第一個失敗：${failed}）；合計 ${total}s"; exit 1
fi
