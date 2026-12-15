#!/usr/bin/env bash
# 付費實驗（run.sh 不會呼叫這支）：對 settle、allocate 的每個倖存 mutant，請 claude -p 寫一個殺死它的測試，
# 原始回覆凍結到 lab/runs/ch18/<variant>/<mutant>.json。過濾與評分交給 filter.py（run.sh 重播）。
# 用法：bash agent_experiment.sh <ach|spec> [mutant 名稱...]     不給名稱 = 全部倖存者
#   例：bash agent_experiment.sh ach tabsplit.allocate.x_allocate__mutmut_27
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
VARIANT="$1"; shift
MODEL=claude-haiku-5-5
SCRATCH=/tmp/av-scratch/ch18
WS="$SCRATCH/ws"
OUT="$AV_ROOT/lab/runs/ch18/$VARIANT"

# 保險絲一：scratch 必須在任何 git repo 之外
mkdir -p "$SCRATCH"
if git -C "$SCRATCH" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "!!! $SCRATCH 在 git repo 裡，停止" >&2; exit 3
fi
# 保險絲二：結束時確認課程 repo 的 HEAD 沒變
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT

# 中性副本 + mutmut 設定 + 跑一次 mutmut（prompt 需要倖存者清單與 mutant 內容）
if [ ! -d "$WS/mutants" ]; then
  bash "$AV_ROOT/lab/tools/agent-copy.sh" "$WS" >/dev/null
  cat "$HERE/mutmut.toml" >> "$WS/pyproject.toml"
  (cd "$WS" && mutmut run >/dev/null 2>&1)
fi
if [ $# -eq 0 ]; then
  set -- $(cd "$HERE" && python -c 'from mut import verdicts; from pathlib import Path
print(" ".join(n for n, s in verdicts(Path("'"$WS"'")).items() if s == "survived"))')
fi

mkdir -p "$OUT"
[ -f "$OUT/meta.txt" ] || {
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "prompt template: lab/ch18/prompts/$VARIANT.txt（context 由 make_prompt.py 組；每個 mutant 的完整 prompt 存在 <mutant>.prompt.txt）"
  echo "cwd: $WS (lab/tools/agent-copy.sh 產生的中性副本，另加 [tool.mutmut]；模型沒有任何工具，不會讀到它)"
  echo "command: claude -p \"\$(cat <mutant>.prompt.txt)\" --setting-sources '' --strict-mcp-config --disable-slash-commands --no-session-persistence --output-format json --tools '' --max-budget-usd 0.05 --model $MODEL"
} > "$OUT/meta.txt"

for name in "$@"; do
  short="${name#tabsplit.}"
  [ -e "$OUT/$short.json" ] && { echo "skip $short（已凍結，不覆蓋）"; continue; }
  (cd "$HERE" && python make_prompt.py "$WS" "$name" "$VARIANT") > "$OUT/$short.prompt.txt"
  (cd "$WS" && claude -p "$(cat "$OUT/$short.prompt.txt")" \
     --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
     --output-format json --tools "" --max-budget-usd 0.05 --model "$MODEL" < /dev/null) \
     > "$OUT/$short.json" || echo "$short: claude exit=$?" >> "$OUT/meta.txt"
  python -c 'import json,sys; r=json.load(open(sys.argv[1])); print(sys.argv[2], r.get("total_cost_usd"), r.get("num_turns"), ",".join(r.get("modelUsage") or {}))' \
     "$OUT/$short.json" "$short" | tee -a "$OUT/costs.txt"
done
python "$AV_ROOT/lab/tools/scrub-runs.py" && python "$AV_ROOT/lab/tools/scrub-runs.py" --check
