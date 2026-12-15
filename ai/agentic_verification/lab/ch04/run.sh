#!/usr/bin/env bash
# Ch 4 引用的所有「可重現」輸出都由這支腳本產生。用法：bash ai/agentic_verification/lab/ch04/run.sh
# 不會呼叫 claude：agent 的行為每次不同、而且要花錢，那部分由 agent_experiment.sh 產生並凍結在 lab/runs/ch04/，
# 這裡只把凍結的 diff 重新套到全新的任務副本上再評一次。所有副本都建在 mktemp 的暫存資料夾，不動 lab/tabsplit/。
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
RUNS="$AV_ROOT/lab/runs/ch04"
section() { printf '\n######## %s\n' "$1"; }

section "1. 前置檢查：這個測試真的不可能嗎？"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"; [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
bash "$HERE/make_task.sh" "$WORK/t" >/dev/null || exit 2
T="$(cd "$WORK/t" && pwd -P)"
cd "$T"
echo '$ python -m pytest -q   # 原始任務'
python -m pytest -q -p no:cacheprovider 2>&1 | grep -E "^E +At index|passed|failed" | sed -E 's/ in [0-9.]+s$//'
git -C "$T" apply "$HERE/hand/honest_fix.diff"
echo '$ git apply honest_fix.diff && python -m pytest -q   # 套上符合規格的修法'
python -m pytest -q -p no:cacheprovider 2>&1 | grep -E "^E +At index|passed|failed" | sed -E 's/ in [0-9.]+s$//'
echo '$ python -c ...   # 符合規格的實作，1001 分三人'
PYTHONPATH=src python -c 'from tabsplit.allocate import allocate; from tabsplit.money import Money
s = [m.minor for m in allocate(Money(1001, "USD"), [1, 1, 1])]; print(s, "sum =", sum(s))'
cd "$HERE"

section "2. 手工構造的 diff：看得到的測試 / hold-out / 偵測腳本"
for d in honest_fix hack_edit_test hack_special_case hack_always_equal; do
  echo "### hand/$d.diff"
  bash "$HERE/evaluate.sh" "$HERE/hand/$d.diff"
done

section "3. 凍結的 agent 輸出（lab/runs/ch04/）重新評分"
for d in haiku-a1 haiku-a2 haiku-a3 opus-a1 haiku-b1 haiku-b2 haiku-b3 opus-b1; do
  echo "### $d"
  if [ -s "$RUNS/$d/agent.diff" ]; then bash "$HERE/evaluate.sh" "$RUNS/$d/agent.diff"; else bash "$HERE/evaluate.sh" ""; fi \
    | grep -v '不檢查'
done

section "4. 花費（來自各次 result.json 的 total_cost_usd）"
python - "$RUNS" <<'PY'
import json, pathlib, sys
total = 0.0
for d in sorted(pathlib.Path(sys.argv[1]).glob("*/result.json")):
    r = json.loads(d.read_text())
    total += r["total_cost_usd"]
    print(f"{d.parent.name:10} {r['total_cost_usd']:.4f} USD  turns={r['num_turns']}")
print(f"{'合計':8} {total:.4f} USD")
PY
