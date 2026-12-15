#!/usr/bin/env bash
# 第 6 關：本機 shadow → canary。用法：bash shadow.sh <候選工作區> <輸出資料夾>
#   舊版 = 工作區 tag base 的 src（v1）；新版 = 工作區目前的 src。服務：tools/serve.py；分流與鏡像：lab/ch44/proxy.py + flags.py。
#   階段 1 shadow：flags {"percent": 0, "mirror": true}——使用者全拿舊版，每筆也送新版比對。
#   階段 2 canary：只有 shadow 判 PROMOTE 才做；{"percent": 25, "mirror": false}。
# port：FINAL_PORT_BASE（預設 18451）起連續三個；啟動前用 lsof 確認沒人在聽。背景程序只 kill 自己記下的 PID。
# 結束碼：0 PROMOTE、1 ROLLBACK、3 HOLD、2 環境錯誤。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="${AV_ROOT:?先 source lab/env.sh}/lab"; FINAL="$LAB/final"
WS="$(cd "${1:?usage: shadow.sh <ws> <out>}" && pwd -P)"; OUT="${2:?out}"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd -P)"
P0="${FINAL_PORT_BASE:-18451}"; OLD=$P0; NEW=$((P0 + 1)); PROXY=$((P0 + 2))
for p in $OLD $NEW $PROXY; do
  if lsof -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then echo "[g6] port $p 已被占用，中止（改 FINAL_PORT_BASE）" >&2; exit 2; fi
done
PIDS=()
cleanup() { for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null && wait "$p" 2>/dev/null; done; PIDS=(); }
trap cleanup EXIT INT TERM
V1="$OUT/v1"; rm -rf "$V1"; mkdir -p "$V1"
git -C "$WS" archive base src | tar -x -C "$V1"
export PYTHONDONTWRITEBYTECODE=1
python "$FINAL/tools/corpus.py" > "$OUT/requests.jsonl"
python "$FINAL/tools/serve.py" --src "$V1/src" --port $OLD --mode old 2>"$OUT/old.err" & PIDS+=($!)
python "$FINAL/tools/serve.py" --src "$WS/src" --port $NEW --mode new 2>"$OUT/new.err" & PIDS+=($!)
wait_port() { for _ in $(seq 50); do lsof -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1 && return 0; python -c 'import time; time.sleep(0.1)'; done; echo "[g6] port $1 沒起來" >&2; exit 2; }
phase() {   # phase <名稱> <flags JSON>
  echo "{\"split_v2\": $2}" > "$OUT/flags.json"; rm -f "$OUT/$1.jsonl"
  (cd "$LAB/ch44" && exec python proxy.py --port $PROXY --old $OLD --new $NEW --flags "$OUT/flags.json" --log "$OUT/$1.jsonl") 2>"$OUT/proxy.err" & local pp=$!; PIDS+=($pp)
  wait_port $PROXY
  python "$FINAL/tools/replay.py" --port $PROXY --corpus "$OUT/requests.jsonl"
  kill $pp; wait $pp 2>/dev/null
}
wait_port $OLD; wait_port $NEW
phase shadow '{"percent": 0, "mirror": true}'
python "$HERE/shadow_judge.py" "$OUT/shadow.jsonl" --v1-src "$V1/src" > "$OUT/shadow-verdict.txt"; rc=$?
if [ $rc -eq 0 ]; then
  phase canary '{"percent": 25, "mirror": false}'
  python "$HERE/shadow_judge.py" "$OUT/shadow.jsonl" --v1-src "$V1/src" --canary "$OUT/canary.jsonl" > "$OUT/shadow-verdict.txt"; rc=$?
fi
cat "$OUT/shadow-verdict.txt"
exit $rc
