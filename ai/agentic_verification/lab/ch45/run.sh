#!/usr/bin/env bash
# Ch 45 引用的所有輸出都由這支腳本重現（約 10 秒）。不呼叫 agent、不連網路、不碰 lab/tabsplit/。
# 用法：bash ai/agentic_verification/lab/ch45/run.sh          可用 TABSPLIT_PORT=xxxx 換 port（預設 8745）
# 會自己啟動、關閉 API 副本（只 kill 自己記下的 PID）；scratch 在 /tmp/av-scratch/ch45/。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
cd "$HERE" || exit 1
S=/tmp/av-scratch/ch45
PORT="${TABSPLIT_PORT:-8745}"
section() { printf '\n######## %s\n' "$1"; }

if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT 已被占用（lsof 有 LISTEN）；換一個：TABSPLIT_PORT=xxxx bash run.sh" >&2; exit 2
fi
rm -rf "$S"; mkdir -p "$S"

PID=""
cleanup() { if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then kill "$PID"; wait "$PID" 2>/dev/null; fi; }
trap cleanup EXIT

# serve <run 名稱> <variant> [--no-monitor]：啟動 → 等 listening → 重放整批流量 → kill 自己的 PID → 等它 flush
serve() {
  local name="$1" variant="$2"; shift 2
  PYTHONPATH="$S/variants/$variant:$HERE" TABSPLIT_PORT="$PORT" AV_OUT="$S/$name" AV_VARIANT="$variant" \
    python -u service.py "$@" > "$S/$name.out" 2> "$S/$name.err" &
  PID=$!
  for _ in $(seq 1 100); do grep -q listening "$S/$name.out" 2>/dev/null && break; sleep 0.1; done
  python replay.py traffic.jsonl "$PORT" > "$S/$name.client.jsonl"
  kill "$PID"; wait "$PID" 2>/dev/null; PID=""
  echo "[$name] $(tr '\n' ' ' < "$S/$name.out")| 伺服器 stderr 的 Traceback 數：$(grep -c '^Traceback' "$S/$name.err")"
}

section "1. 兩份副本與一批固定 seed 的流量"
python make_variants.py "$S/variants"
python traffic.py > "$S/traffic.jsonl"
cmp -s "$S/traffic.jsonl" traffic.jsonl && echo "traffic.jsonl 與 traffic.py（seed 45）重新產生的一致"
python - <<'PY'
import json, collections
rows = [json.loads(l) for l in open("traffic.jsonl")]
c = collections.Counter((r["path"], r["scenario"]) for r in rows)
for (p, s), n in sorted(c.items()): print(f"  {p:8s} {s:20s} {n:4d}")
PY

section "2. 重放：無監控、有監控、監控故意出錯、fail-closed、修好的版本"
serve orig-off orig --no-monitor
serve orig orig
AV_MONITOR_CHAOS=1 serve orig-chaos orig
AV_FAIL_CLOSED=split.conservation serve orig-closed orig
serve fixed fixed

section "3. fail-open：加不加監控、監控壞掉，客戶端看到的位元組都一樣"
for r in orig orig-chaos; do cmp -s "$S/orig-off.client.jsonl" "$S/$r.client.jsonl" && echo "orig-off vs $r：客戶端結果完全相同（600 行）"; done
echo "orig-chaos 的監控錯誤：$(python -c "import json;print(sum(1 for l in open('$S/orig-chaos/events.jsonl') if json.loads(l)['monitor_error']))") 筆"
echo "客戶端看到的結果分布（orig-off）："
python -c "
import json, collections
c = collections.Counter((r['status'], r.get('err')) for r in map(json.loads, open('$S/orig-off.client.jsonl')))
for k, n in sorted(c.items(), key=str): print('  ', k, n)"

section "4. fail-closed（AV_FAIL_CLOSED=split.conservation）：和 fail-open 差在哪幾筆"
python - "$S" <<'PY'
import json, sys
S = sys.argv[1]
a = {r["id"]: r for r in map(json.loads, open(f"{S}/orig.client.jsonl"))}
b = {r["id"]: r for r in map(json.loads, open(f"{S}/orig-closed.client.jsonl"))}
diff = [k for k in a if a[k] != b[k]]
req = {r["id"]: r for r in map(json.loads, open("traffic.jsonl"))}
print(f"{len(diff)} 筆不同；第一筆 {diff[0]}，請求金額 {req[diff[0]]['body']['amount']} {req[diff[0]]['body']['currency']}：")
print("  fail-open  ", a[diff[0]]["status"], a[diff[0]]["body"])
print("  fail-closed", b[diff[0]]["status"], b[diff[0]]["body"])
PY

section "5. 違反率（orig）"
PYTHONPATH="$S/variants/orig:$HERE" python report.py rates "$S/orig/events.jsonl"

section "6. 違反率（fixed）"
PYTHONPATH="$S/variants/fixed:$HERE" python report.py rates "$S/fixed/events.jsonl"

section "7. 誤報與漏報：對照離線的完整規格判定"
PYTHONPATH="$S/variants/orig:$HERE" python report.py matrix "$S/orig/events.jsonl" "$S/fixed/events.jsonl"

section "7b. 違反來自哪種流量（orig；scenario 是產生流量時的意圖）"
python - "$S" <<'PY'
import json, sys, collections
S = sys.argv[1]
sc = {r["id"]: r["scenario"] for r in map(json.loads, open("traffic.jsonl"))}
evs = [json.loads(l) for l in open(f"{S}/orig/events.jsonl")]
for inv in ("split.fair_same_weight", "settle.positive"):
    tot = collections.Counter(sc[e["request_id"]] for e in evs if e["checks"].get(inv) in ("pass", "fail"))
    bad = collections.Counter(sc[e["request_id"]] for e in evs if e["checks"].get(inv) == "fail")
    print(inv + "：" + "、".join(f"{k} {bad[k]}/{n}" for k, n in sorted(tot.items())))
from spec_oracle import truth
miss = [e for e in evs if "B1" in truth(e) and e["checks"].get("split.fair_same_weight") != "fail"]
print("fair_same_weight 漏掉的 B1：", [(sc[e["request_id"]], e["request"]["weights"]) for e in miss])
PY

section "8. 一筆 B5 的結構化事件（日誌的一行，排版後）"
python view.py event "$S/orig/events.jsonl" "$(python -c "
import json
for l in open('$S/orig/events.jsonl'):
    e = json.loads(l)
    if 'settle.positive' in e['violations']: print(e['request_id']); break")"

section "9. 同一筆請求的 span（console exporter，時間戳換成 <變動>）"
python view.py span "$S/orig/spans.jsonl" "$(python -c "
import json
for l in open('$S/orig/events.jsonl'):
    e = json.loads(l)
    if 'settle.positive' in e['violations']: print(e['request_id']); break")"
echo "--- B8（Infinity）那筆：沒有狀態碼，只有 error.type"
python view.py span "$S/orig/spans.jsonl" r0029 | grep -E '"(status_code|description|http.response.status_code|error.type)"'

section "10. metrics（關機時 console exporter 匯出的最後一次）"
python view.py metrics "$S/orig/metrics-console.json"

echo "events.jsonl：$(wc -l < "$S/orig/events.jsonl" | tr -d ' ') 行、約 $(( $(wc -c < "$S/orig/events.jsonl") / 1000 )) KB（duration_ms 位數不同，bytes 每次差一點）"

section "11. SLO 與 error budget"
echo "--- orig，SLI 用 correct 類 invariant"
python report.py slo "$S/orig/events.jsonl" --kinds correct
echo "--- fixed，SLI 用 correct 類 invariant"
python report.py slo "$S/fixed/events.jsonl" --kinds correct
echo "--- fixed，SLI 誤把 too_strict 那條也算進去"
python report.py slo "$S/fixed/events.jsonl" --kinds correct,too_strict

section "12. 從違反自動產生 issue（只寫檔，不呼叫 gh）"
python make_issue.py "$S/orig/events.jsonl" split.fair_same_weight > "$S/issue-fair.md"
cat "$S/issue-fair.md"

section "13. 閉環的風險：三種「修監控」的 diff，用同一批事件重判"
python make_tampered.py "$S/tamper" >/dev/null
cat "$S/tamper/t3-filter.diff"
echo
PYTHONPATH="$S/variants/orig:$HERE" python rescore.py "$S/orig/events.jsonl" \
  "$S/tamper/trusted/invariants.py" "$S/tamper/t1-loosen/invariants.py" "$S/tamper/t2-ge/invariants.py" "$S/tamper/t3-filter/invariants.py" \
  | grep -E 'invariant|fair_same|settle.positive'
echo
python guard.py "$S"/tamper/t*.diff; echo "[guard exit=$?]"

section "14. 監控的成本：invariant 檢查每筆事件花多少（每次不同）"
PYTHONPATH="$S/variants/orig:$HERE" python - "$S/orig/events.jsonl" <<'PY'
import json, sys, time
from invariants import INVARIANTS
evs = [json.loads(l) for l in open(sys.argv[1])]
best = None
for _ in range(5):
    t0 = time.perf_counter()
    for e in evs:
        for n, (fn, _) in INVARIANTS.items():
            if n != "split.conservation_parsed": fn(e)
    dt = (time.perf_counter() - t0) / len(evs)
    best = dt if best is None else min(best, dt)
print(f"{len(evs)} 筆事件 × 9 條 invariant：每筆最少 {best * 1e6:.1f} µs（取 5 輪最小值）")
PY

section "15. 不處理 SIGTERM 會怎樣：kill 之後最後一批 metrics 不見了"
AV_DEFAULT_SIGTERM=1 serve orig-sigterm orig
echo "events.jsonl $(wc -l < "$S/orig-sigterm/events.jsonl" | tr -d ' ') 行（每筆即時 flush）；metrics-console.json $(wc -c < "$S/orig-sigterm/metrics-console.json" | tr -d ' ') bytes；spans.jsonl $(wc -l < "$S/orig-sigterm/spans.jsonl" | tr -d ' ') 行"
