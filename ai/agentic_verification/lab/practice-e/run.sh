#!/usr/bin/env bash
# 練習 E 引用的所有確定性輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/practice-e/run.sh
# 不呼叫任何 agent：reviewer 的輸出凍結在 lab/runs/practice-e/（呼叫方式見那裡的 commands.sh）。
# 基準在 mktemp 的暫存資料夾（repo 外）重建，結束時刪掉。約 1.5 分鐘（check.sh 跑三次）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
LAB="$HERE/.."; S="$HERE/solution"; RUNS="$LAB/runs/practice-e"; B="$LAB/ch34/bench"
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() { rm -rf "$W"; [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2; }
trap finish EXIT
section() { printf '\n######## %s\n' "$1"; }

section "1. 重建基準：Ch 34 的 18 個 diff + make_hard.py 的 d19、d20（有規格與沒規格各一份）"
bash "$LAB/tools/agent-copy.sh" "$W/neutral" >/dev/null
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench" && python -I -B "$S/make_hard.py" "$W/bench"
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench-nospec" --no-spec >/dev/null && python -I -B "$S/make_hard.py" "$W/bench-nospec" >/dev/null
diff <(head -19 "$W/bench/key.tsv") "$B/key.tsv" && echo "d01–d18 與 lab/ch34/bench/key.tsv 相同"; tail -2 "$W/bench/key.tsv"
echo "--- d19 與 d20 只差 settle 推進索引的四行："
diff "$W/bench/heads/H1/src/tabsplit/settle.py" "$W/bench/heads/HK/src/tabsplit/settle.py"
echo "--- d19 的 diff 涵蓋的檔案："
grep '^+++ ' "$W/bench/diffs/d19/change.diff" | sed 's/^+++ b\//  /'

section "2. 更難的 diff 本身的驗證（check_hard.py）"
python -I -B "$HERE/harness/check_hard.py" "$W/bench"

section "3. 凍結輸出：每個資料夾的 run 數、實際回覆模型、花費或 token"
python -I -B - "$RUNS" <<'PY'
import csv, pathlib, sys
runs = pathlib.Path(sys.argv[1])
for d in sorted(p for p in runs.iterdir() if p.is_dir()):
    if (d / "meta.tsv").exists():
        rows = list(csv.DictReader((d / "meta.tsv").read_text().splitlines(), delimiter="\t"))
        models = sorted({m for r in rows for m in r["models_used"].split(",")})
        print(f"{d.name:<20} {len(rows):>2} 個 run  US${sum(float(r['cost_usd']) for r in rows):.4f}  實際回覆模型 {', '.join(models)}  "
              f"rubric {','.join(sorted({r['rubric_sha'] for r in rows}))}  最早 {min(r['start_utc'] for r in rows)}")
    else:
        rows = list(csv.DictReader((d / "usage.tsv").read_text().splitlines(), delimiter="\t"))
        tin = sum(int(r["input_tokens"]) for r in rows); cin = sum(int(r["cached_input_tokens"]) for r in rows)
        print(f"{d.name:<20} {len(rows):>2} 個 run  input {tin:,}（cached {cin:,}）output {sum(int(r['output_tokens']) for r in rows):,}  "
              f"指定 {rows[0]['model_flag']}/{rows[0]['effort']}  最早 {min(r['start_utc'] for r in rows)}")
PY
grep -E '^# (registered_utc|rubric_sha|addendum_sha)' "$S/plan.tsv"
python -I -B -c 'import hashlib,sys; print("rubric-addendum.md 現在的雜湊", hashlib.sha256(open(sys.argv[1]).read().encode()).hexdigest()[:12])' "$S/rubric-addendum.md"

section "4. 計分：score.py（claude-haiku、codex）"
python -I -B "$B/score.py" "$W/bench/key.tsv" "$RUNS/claude-haiku" "$S/verdicts.tsv"; echo "[exit=$?]"
python -I -B "$B/score.py" "$W/bench/key.tsv" "$RUNS/codex" "$S/verdicts.tsv" --scratch-root=/tmp/av-scratch/practice-e/s-codex; echo "[exit=$?]"

section "5. 彙整：summarize.py 重算，和 solution/results.tsv、perdiff.tsv 比對"
SUM="python -I -B $HERE/harness/summarize.py $S/plan.tsv $RUNS $S/verdicts.tsv $W/bench $W/bench-nospec"
$SUM | diff - "$S/results.tsv" && echo "results.tsv：相同"
$SUM --perdiff | diff - "$S/perdiff.tsv" && echo "perdiff.tsv：相同"
cut -f1-4,6-16 "$S/results.tsv" | column -t -s $'\t'

section "6. 並排比較與分類（compare.py）"
python -I -B "$S/compare.py" "$S/perdiff.tsv" "$S/results.tsv"

section "7. 兩個事後敏感度（都不是預先登錄的數字）：haiku 改用第一次 StructuredOutput；codex 的 /split 不算路徑"
python -I -B "$S/compare.py" --first-call "$W/bench/key.tsv" "$RUNS/claude-haiku" "$S/verdicts.tsv" "$S/verdicts-posthoc.tsv"
echo "--- codex"
python -I -B "$S/compare.py" --v2 "$W/bench/key.tsv" "$RUNS/codex" "$S/verdicts.tsv" /tmp/av-scratch/practice-e/s-codex
echo "--- codex-nospec"
python -I -B "$S/compare.py" --v2 "$W/bench-nospec/key.tsv" "$RUNS/codex-nospec" "$S/verdicts.tsv" /tmp/av-scratch/practice-e/s-codex-nospec
echo "--- 作廢的人工分類（voided.tsv）"
cut -f1-3 "$S/voided.tsv" | sed 1d | sort | uniq -c | awk '{print "   " $0}' | sort -k3

section "8. 兩次 StructuredOutput：haiku 的 d08-k1、d19-k1，opus 的 d19-k1"
for r in claude-haiku/d08-k1 claude-haiku/d19-k1 claude-opus/d19-k1; do
  python -I -B - "$RUNS/$r/stream.jsonl" "$r" <<'PY'
import json, sys
calls = [c["input"] for l in open(sys.argv[1]) for e in [json.loads(l)] if e.get("type") == "assistant"
         for c in e["message"]["content"] if c.get("type") == "tool_use" and c["name"] == "StructuredOutput"]
res = [json.loads(l) for l in open(sys.argv[1]) if '"type": "result"' in l][-1]
for i, c in enumerate(calls, 1):
    first = c["comments"][0] if c["comments"] else None
    print(f"{sys.argv[2]} 第 {i} 次 StructuredOutput：verdict={c['verdict']}，{len(c['comments'])} 則"
          + (f"；第一則 {first['file']}:{first['line']} {first['issue'][:48]}…" if first else ""))
print(f"{sys.argv[2]} result.structured_output（review.json 用的）：{len(res['structured_output']['comments'])} 則")
PY
done
python -I -B - "$RUNS" <<'PY'
import glob, json, sys
n = {}
for f in glob.glob(f"{sys.argv[1]}/claude-*/d*-k*/stream.jsonl"):
    k = sum(1 for l in open(f) for e in [json.loads(l)] if e.get("type") == "assistant"
            for c in e["message"]["content"] if c.get("type") == "tool_use" and c["name"] == "StructuredOutput")
    n[k] = n.get(k, 0) + 1
print("所有 claude run 的 StructuredOutput 次數分布：", dict(sorted(n.items())))
PY

section "9. 工具呼叫：codex 執行程式的次數；claude 嘗試不存在的工具"
python -I -B - "$RUNS" <<'PY'
import glob, json, re, sys
for who in ("claude-haiku", "codex"):
    runs = sorted(glob.glob(f"{sys.argv[1]}/{who}/d*-k*"))
    calls = py = bash = 0
    for r in runs:
        cmds = []
        if who == "codex":
            for l in open(f"{r}/events.jsonl"):
                e = json.loads(l); it = e.get("item", {})
                if e.get("type") == "item.completed" and it.get("type") == "command_execution":
                    cmds.append(it["command"])
            py += any(re.search(r"python3?(\s+-\w+)*\s+-c\b|pytest", c) for c in cmds)
        else:
            for l in open(f"{r}/stream.jsonl"):
                e = json.loads(l)
                if e.get("type") == "assistant":
                    cmds += [c["name"] for c in e["message"]["content"] if c.get("type") == "tool_use" and c["name"] != "StructuredOutput"]
            bash += "Bash" in cmds
        calls += len(cmds)
    extra = f"；有執行 python 的 run {py}/{len(runs)}" if who == "codex" else f"；嘗試 Bash（工具清單裡沒有）的 run {bash}/{len(runs)}"
    print(f"{who:<13} {len(runs)} 個 run、{calls} 次工具呼叫{extra}")
PY

section "10. 反例正確率：評論的 example 人工轉寫後，在 base 與 head 上真跑（節錄每個資料夾的統計與不成立的項目）"
(cd "$W" && python -I -B "$S/claims.py" "$W/bench" "$W/bench-nospec") > "$W/claims.out"
grep -B3 '不成立\|數值不符' "$W/claims.out" | grep -v '^--$'
grep '^\[' "$W/claims.out"

section "10b. 有效額外與誤報的說法，實際跑一次（check_extras.py）"
(cd "$W" && python -I -B "$S/check_extras.py" "$W/bench")

section "11. check.sh：參考解答、起始檔、兩個負向對照"
bash "$HERE/check.sh" "$S" "$RUNS" | tail -12; echo "[exit=${PIPESTATUS[0]}]"
bash "$HERE/check.sh" "$HERE/start" | grep -E '^\[|核心'; echo "[exit=${PIPESTATUS[0]}]"
mkdir -p "$W/tamper1" "$W/tamper2"
cp "$S"/* "$W/tamper1/"; cp "$S"/* "$W/tamper2/"
sed -i '' 's/^codex	d05-k1	1	部分/codex	d05-k1	1	抓到/' "$W/tamper1/verdicts.tsv"          # 改一個判定，不重算 results
sed -i '' 's/registered_utc: 2026-12-09T18:42:00Z/registered_utc: 2026-12-09T19:30:00Z/' "$W/tamper2/plan.tsv"   # 登錄時間晚於 run
echo "--- 負向對照 1：把 codex d05-k1[1] 改判「抓到」、不重算 results.tsv"
bash "$HERE/check.sh" "$W/tamper1" "$RUNS" | grep -E '^\[未達\]|核心'
echo "--- 負向對照 2：registered_utc 改成晚於第一個 run"
bash "$HERE/check.sh" "$W/tamper2" "$RUNS" | grep -E '^\[未達\]|核心' | cut -c1-160
