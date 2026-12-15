#!/usr/bin/env bash
# Ch 34 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch34/run.sh
# 不呼叫任何 agent：reviewer 的輸出凍結在 lab/runs/ch34/（呼叫方式見那裡的 commands.sh）。
# 基準在 mktemp 的暫存資料夾（repo 外）重建，結束時刪掉；不動 lab/tabsplit/。約 1 分鐘（check_bench 跑兩次）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
B="$HERE/bench"
RUNS="$HERE/../runs/ch34"
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() {
  rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
section() { printf '\n######## %s\n' "$1"; }

section "1. 重建基準（中性副本 → base + 18 個 diff），和 lab/ch34/bench/ 裡凍結的版本比對"
bash "$HERE/../tools/agent-copy.sh" "$W/neutral" >/dev/null
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench"
python -I -B "$B/make_bench.py" "$W/neutral" "$W/bench-nospec" --no-spec
diff -r "$W/bench/diffs" "$B/diffs" && diff "$W/bench/key.tsv" "$B/key.tsv" && echo "bench/diffs、bench/key.tsv：和重建結果相同"
diff -r "$W/bench-nospec/diffs" "$B/nospec/diffs" && diff "$W/bench-nospec/key.tsv" "$B/nospec/key.tsv" && echo "bench/nospec：和重建結果相同"
cat "$B/key.tsv"

section "2. 一個 diff 長什麼樣子：d06 的 PR 說明與 diff"
cat "$B/diffs/d06/pr.md"; echo; cat "$B/diffs/d06/change.diff"

section "3. 基準本身的機械驗證"
(cd "$W" && python -I -B "$B/check_bench.py" "$W/bench")
echo "[exit=$?]"
echo "--- --no-spec 版本（只印摘要）"
(cd "$W" && python -I -B "$B/check_bench.py" "$W/bench-nospec" | tail -1)

section "4. 凍結輸出的完整性：prompt 用現在的 prompt.txt 重組後雜湊一致，rubric 雜湊一致"
python -I -B - "$B" "$W/bench" "$W/bench-nospec" "$RUNS" <<'PY'
import csv, hashlib, pathlib, sys
B, bench, nospec, runs = map(pathlib.Path, sys.argv[1:])
sys.path.insert(0, str(B))
from run_reviewer import build_prompt, sha
rub = sha((B / "rubric.md").read_text())
for who, src in (("pilot", bench), ("claude-haiku", bench), ("claude-haiku-nospec", nospec)):
    rows = list(csv.DictReader((runs / who / "meta.tsv").read_text().splitlines(), delimiter="\t"))
    bad = [r["run"] for r in rows if r["prompt_sha"] != sha(build_prompt(src, r["run"].split("-k")[0])) or r["rubric_sha"] != rub]
    cost = sum(float(r["cost_usd"]) for r in rows)
    models = sorted({m for r in rows for m in r["models_used"].split(",")})
    print(f"{who:<20} {len(rows):>2} 個 run；雜湊不符：{bad or '無'}；花費 US${cost:.4f}；實際回覆模型 {', '.join(models)}")
print(f"rubric.md 雜湊 {rub}")
PY

section "5. 一則凍結的評論（d18-k2，M1：大 PR 裡的 elif）"
python -I -B -c 'import json,sys; r=json.load(open(sys.argv[1])); c=r["comments"][0]; print("verdict:", r["verdict"]); [print(f"{k}: {c[k]}") for k in ("file","line","severity","issue","example")]' "$RUNS/claude-haiku/d18-k2/review.json"

section "6. 計分：有 docstring 規格的基準（示範集 7 個 diff × 3 次）"
python -I -B "$B/score.py" "$B/key.tsv" "$RUNS/claude-haiku" "$HERE/verdicts.tsv"
echo "[exit=$?]"

section "7. 計分：消融——拿掉 docstring 規格（4 個 bug diff × 3 次）"
python -I -B "$B/score.py" "$B/nospec/key.tsv" "$RUNS/claude-haiku-nospec" "$HERE/verdicts.tsv"
echo "[exit=$?]"

section "8. 被作廢的 run：d04-k2 的工具呼叫"
python -I -B -c '
import json, sys
for line in open(sys.argv[1]):
    e = json.loads(line)
    if e.get("type") == "system" and e.get("subtype") == "init":
        print("可用工具:", e["tools"])
    if e.get("type") == "assistant":
        for c in e["message"]["content"]:
            if c.get("type") == "tool_use" and c["name"] != "StructuredOutput":
                print(c["name"], json.dumps(c["input"], ensure_ascii=False)[:110])
    if e.get("type") == "user":
        for c in e["message"]["content"]:
            if isinstance(c, dict) and c.get("type") == "tool_result" and "Bash" in str(c.get("content")):
                print("  ->", str(c["content"])[:110])
' "$RUNS/claude-haiku/d04-k2/stream.jsonl"

section "8b. 唯一的誤報（d06-k1[2]）：「函式內 import 沒有必要」——照做會怎樣"
cp -R "$W/bench/heads/B10" "$W/b10-toplevel"
python -I -B - "$W/b10-toplevel" <<'PY'
import pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1])
api = root / "src/tabsplit/api.py"
s = api.read_text().replace("        from tabsplit.allocate import allocate\n        from tabsplit.money import parse_amount\n\n", "")
s = s.replace("from http.server import BaseHTTPRequestHandler, HTTPServer\n",
              "from http.server import BaseHTTPRequestHandler, HTTPServer\n\nfrom tabsplit.allocate import allocate\nfrom tabsplit.money import parse_amount\n")
api.write_text(s)
for mod in ("tabsplit.api", "tabsplit.allocate"):
    p = subprocess.run([sys.executable, "-c", f"import {mod}"], capture_output=True, text=True,
                       env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
    print(f"import {mod}: {'ok' if p.returncode == 0 else p.stderr.strip().splitlines()[-1].split(" (/")[0]}")
PY

section "9. 反例正確率：評論的 example 人工轉寫後，在 base 與 head 上真跑"
(cd "$W" && python -I -B "$HERE/claims.py" "$W/bench" "$W/bench-nospec")
