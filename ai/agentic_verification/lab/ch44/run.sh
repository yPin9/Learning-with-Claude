#!/usr/bin/env bash
# Ch 44 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch44/run.sh
#
# 自己啟動、自己關閉所有服務：每個背景程序的 PID 都記在 PIDS，結束（含中斷）時只 kill 這些 PID。
# port 可用環境變數覆寫；啟動前用 lsof 確認沒人在聽，有人就中止（8765 被本機別的服務占用，不要用）。
#   OLD_PORT（舊版 / 基準）預設 18441、NEW_PORT（候選版）預設 18442、PROXY_PORT 預設 18443
# scratch 在 /tmp/av-scratch/ch44/（版本副本、紀錄檔、伺服器 stderr）；不寫 repo、不執行任何 git 指令。
# 決定性：請求集合、分類計數、flag 分桶每次相同；延遲（ms）與延遲比值每次不同。約 35 秒。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
unset CI
export PYTHONDONTWRITEBYTECODE=1
S=/tmp/av-scratch/ch44
OLD_PORT="${OLD_PORT:-18441}"; NEW_PORT="${NEW_PORT:-18442}"; PROXY_PORT="${PROXY_PORT:-18443}"
rm -rf "$S/versions" "$S/logs"; mkdir -p "$S/logs"
export HYPOTHESIS_STORAGE_DIRECTORY="$S/hyp"
cd "$HERE"

PIDS=()
cleanup() { for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null && wait "$p" 2>/dev/null; done; PIDS=(); }
trap cleanup EXIT
trap 'cleanup; exit 130' INT TERM
section() { printf '\n######## %s\n' "$1"; }
for p in "$OLD_PORT" "$NEW_PORT" "$PROXY_PORT"; do
  if lsof -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then echo "port $p 已被占用，中止（用 OLD_PORT/NEW_PORT/PROXY_PORT 換一個）" >&2; exit 2; fi
done
wait_port() { python -c "
import socket, sys, time
for _ in range(100):
    try: socket.create_connection(('127.0.0.1', $1), 0.2).close(); sys.exit(0)
    except OSError: time.sleep(0.1)
sys.exit('port $1 沒有起來')"; }
# port 通了但自己的程序已經死了 = 別人在那個 port 上（啟動後才被搶走），中止，不要把探針送給別人的服務
alive() { kill -0 "$1" 2>/dev/null || { echo "自己的程序 $1 沒活著，port $2 上的是別人：中止" >&2; exit 2; }; }
# 啟動一個 tabsplit API：start_api <紀錄名> <版本目錄> <port>。直接 & 啟動，$! 才是伺服器本身的 PID。
start_api() { TABSPLIT_PORT="$3" PYTHONPATH="$S/versions/$2/src" python -m tabsplit.api 2>>"$S/logs/$1.err" &
  PIDS+=("$!"); wait_port "$3"; alive "$!" "$3"; }
start_proxy() { python proxy.py --port "$PROXY_PORT" --old "$OLD_PORT" --new "$NEW_PORT" --flags "$S/flags.json" --log "$S/logs/$1.jsonl" 2>>"$S/logs/proxy.err" &
  PIDS+=("$!"); wait_port "$PROXY_PORT"; alive "$!" "$PROXY_PORT"; }
setflag() { echo "{\"split_v2\": $1}" > "$S/flags.json"; }
# 一輪比較：compare <紀錄名> <候選版> <flag JSON> <replay 參數...>；舊版固定是 v1
compare() { local name="$1" cand="$2" flag="$3"; shift 3
  rm -f "$S/logs/$name.jsonl"; setflag "$flag"
  start_api "$name-old" v1 "$OLD_PORT"; start_api "$name-new" "$cand" "$NEW_PORT"; start_proxy "$name"
  python replay.py --port "$PROXY_PORT" --corpus "$S/requests.jsonl" "$@"; }

section "0. 版本"
python --version; python -c "import hypothesis, pytest; print('hypothesis', hypothesis.__version__, '/ pytest', pytest.__version__)"

section "1. 建立版本副本，並在每一版上跑 tabsplit 原本的 10 個測試"
python versions.py "$AV_ROOT/lab/tabsplit" "$S/versions"
for v in v1 v2 v2b v3 v4; do
  printf '%-4s ' "$v"; (cd "$S/versions/$v" && PYTHONPATH=src python -m pytest -p no:cacheprovider -q tests 2>&1 | tail -1)
done
echo "== Ch 15 的總和 property（test_total_preserved，seed 0）在 v1 與 v3 上"
for v in v1 v3; do
  printf '%-4s ' "$v"; PYTHONPATH="$S/versions/$v/src" python -m pytest -p no:cacheprovider -q --hypothesis-seed=0 \
    "$AV_ROOT/lab/ch15/py/test_props.py" -k total_preserved 2>&1 | grep -E "^E +(assert [0-9-]+ ==|minor=|ws=)|^[0-9]+ (passed|failed)" | sed 's/^E *//' | tr '\n' ' '; echo
done

section "2. 重放用的請求"
python corpus.py > "$S/requests.jsonl"
python - "$S/requests.jsonl" <<'PY'
import collections, json, re, sys
rs = [json.loads(l) for l in open(sys.argv[1])]
print("共", len(rs), "筆：", dict(collections.Counter(r["src"] for r in rs)))
n = [r for r in rs if r["src"] == "normal"]
print("normal：退款", sum(r["body"]["amount"].startswith("-") for r in n),
      "筆；權重帶前後空白", sum(any(w != w.strip() for w in r["body"]["weights"].values()) for r in n),
      "筆；含算式 1/2*2", sum("1/2*2" in r["body"]["weights"].values() for r in n), "筆")
print("超出權重文法（數字、空白、+-*/().）的請求：",
      dict(collections.Counter(r["src"] for r in rs if any(not re.match(r"^[0-9+\-*/(). ]+$", w) for w in r["body"]["weights"].values()))))
PY

section "3. feature flag：分桶、漸進放量、kill switch、壞掉的設定"
python flags.py "$S"

section "4. A/A：v1 對 v1（量雜訊；應該 0 差異）"
compare aa v1 '{"percent": 0, "mirror": true}'
cleanup
python classify.py "$S/logs/aa.jsonl" "$S/requests.jsonl"
python judge.py "$S/logs/aa.jsonl"

section "5. shadow：v1（服務）對 v2（鏡像），曝光 0%"
compare v2 v2 '{"percent": 0, "mirror": true}'
cleanup
python classify.py "$S/logs/v2.jsonl" "$S/requests.jsonl"
python judge.py "$S/logs/v2.jsonl"

section "6. shadow：v1 對 v2b（修掉空白回歸）"
compare v2b v2b '{"percent": 0, "mirror": true}'
cleanup
python classify.py "$S/logs/v2b.jsonl" "$S/requests.jsonl"
python judge.py "$S/logs/v2b.jsonl"
echo "== 人看過 both-bad 那幾筆、確認是既有的 B2 之後：--known B2"
python judge.py "$S/logs/v2b.jsonl" --known B2 | tail -2
echo "== 同上，但不允許 legal（規格允許的不同答案）自動通過"
python judge.py "$S/logs/v2b.jsonl" --known B2 --allow fix,b9-reject | tail -2

section "7. shadow：v1 對 v3（allocate 被改寫成 float + int()）"
compare v3 v3 '{"percent": 0, "mirror": true}'
cleanup
python classify.py "$S/logs/v3.jsonl" "$S/requests.jsonl"
python judge.py "$S/logs/v3.jsonl" --known B2

section "8. canary（不鏡像）：v3 曝光 10%，只送 normal 流量"
compare c3 v3 '{"percent": 10, "mirror": false}' --src normal
cleanup
python judge.py "$S/logs/c3.jsonl" --truth

section "9. canary（不鏡像）：v4（每請求 +20 ms）曝光 25%，normal 前 300 筆；然後拉 kill switch"
compare c4 v4 '{"percent": 25, "mirror": false}' --src normal --limit 300
python judge.py "$S/logs/c4.jsonl"
echo "== kill switch：改設定檔（不重啟任何程序），再送 normal 後 100 筆"
setflag '{"percent": 25, "kill": true, "mirror": false}'
python replay.py --port "$PROXY_PORT" --corpus "$S/requests.jsonl" --src normal --offset 300
echo "== 藍綠切換：percent 100（全部走 v4 所在的 green），再切回 0"
setflag '{"percent": 100, "mirror": false}'
python replay.py --port "$PROXY_PORT" --corpus "$S/requests.jsonl" --src normal --limit 20
setflag '{"percent": 0, "mirror": false}'
python replay.py --port "$PROXY_PORT" --corpus "$S/requests.jsonl" --src normal --limit 20
cleanup

section "10. 收尾：確認自己的程序都結束了、伺服器 stderr 的例外數"
for p in "$OLD_PORT" "$NEW_PORT" "$PROXY_PORT"; do lsof -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1 && echo "port $p 仍有人在聽！" || echo "port $p 已釋放"; done
for f in "$S"/logs/v2-new.err "$S"/logs/v2-old.err; do printf '%s: ' "$(basename "$f")"; grep -E "^[A-Za-z]+(Error|Exception|Overflow|Operation)" "$f" | sed 's/:.*//' | sort | uniq -c | tr '\n' ' '; echo; done
