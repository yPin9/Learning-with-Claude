#!/usr/bin/env bash
# Ch 37 的付費實驗：同一批 Ch 35 任務，分別用 Inspect AI 與 promptfoo 跑真的模型（claude -p，haiku）。
# 會花錢（2026-12-10 實跑合計見 lab/runs/ch37/*/replies/meta.tsv）；不在 run.sh 裡。
#   bash ai/agentic_verification/lab/ch37/paid.sh [epochs]        預設 3：3 題 × 3 次 × 2 個框架 = 18 次呼叫
#   bash ai/agentic_verification/lab/ch37/paid.sh bare [epochs]   對照組：提示不規定輸出格式，只跑 Inspect（9 次呼叫）
# 每次呼叫 --max-budget-usd 0.10；Inspect 跑完若累計超過 CAP 就不跑 promptfoo。
# 輸出凍結在 lab/runs/ch37/：inspect/replies、inspect/log、promptfoo/replies、promptfoo/results.json、timing.txt
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
MODE=main; if [ "${1:-}" = bare ]; then MODE=bare; shift; fi
EPOCHS="${1:-3}"; CAP=1.00
RUNS="$AV_ROOT/lab/runs/ch37"; S=/tmp/av-scratch/ch37
export PYTHONDONTWRITEBYTECODE=1 NO_COLOR=1 PROMPTFOO_PYTHON="$(command -v python)"
export XDG_DATA_HOME="$S/xdg/data" XDG_CACHE_HOME="$S/xdg/cache"   # Inspect 的 traces/samplebuffer 等，否則寫 ~/Library
mkdir -p "$S"
if git -C "$S" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $S 在 git repo 裡" >&2; exit 2; fi
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
spent() { cat "$RUNS"/*/replies/meta.tsv 2>/dev/null | awk -F'\t' 'NR>1 && $8 ~ /^[0-9.]+$/ {s+=$8} END {printf "%.4f", s}'; }

# 凍結資料夾已存在就拒絕：重跑會把新回覆混進舊的 replies/、在 log/ 多一份 log，run.sh 的重播與重評就不對了
for d in $([ "$MODE" = bare ] && echo inspect-bare || echo "inspect promptfoo"); do
  if [ -e "$RUNS/$d" ]; then echo "!!! $RUNS/$d 已存在；要重跑請先把它移走（凍結結果不覆寫）" >&2; exit 2; fi
done
bash "$AV_ROOT/lab/tools/home-diff.sh" mark
if [ "$MODE" = bare ]; then
  echo "== Inspect AI 對照組：--variant bare --epochs $EPOCHS"
  t0=$(date +%s)
  python "$HERE/inspect/run_inspect.py" --model claudecli/claude-haiku-5-5 --variant bare --epochs "$EPOCHS" \
    --freeze "$RUNS/inspect-bare/replies" --log-dir "$RUNS/inspect-bare/log"
  echo "inspect-bare wall=$(( $(date +%s) - t0 ))s  max_samples=3  $(date '+%F')" >> "$RUNS/timing.txt"
  echo "累計花費 \$$(spent)"
  bash "$AV_ROOT/lab/tools/home-diff.sh" check
  python "$AV_ROOT/lab/tools/scrub-runs.py" ch37 && python "$AV_ROOT/lab/tools/scrub-runs.py" --check ch37
  exit 0
fi
mkdir -p "$RUNS/inspect" "$RUNS/promptfoo"
{ echo "日期 $(date '+%F %T %Z')  epochs/repeat=$EPOCHS"; } > "$RUNS/timing.txt"

echo "== Inspect AI：--epochs $EPOCHS，max_samples=3"
t0=$(date +%s)
python "$HERE/inspect/run_inspect.py" --model claudecli/claude-haiku-5-5 --epochs "$EPOCHS" \
  --freeze "$RUNS/inspect/replies" --log-dir "$RUNS/inspect/log"
echo "inspect   wall=$(( $(date +%s) - t0 ))s  max_samples=3" >> "$RUNS/timing.txt"
echo "累計花費 \$$(spent)"
if awk "BEGIN{exit !($(spent) > $CAP)}"; then echo "超過 CAP=$CAP，不跑 promptfoo"; exit 1; fi

echo "== promptfoo：--repeat $EPOCHS，-j 3"
t0=$(date +%s)
(cd "$HERE/promptfoo" && CH37_FREEZE="$RUNS/promptfoo/replies" "$AV_ROOT/lab/node_modules/.bin/promptfoo" eval \
  -c promptfooconfig.yaml --repeat "$EPOCHS" -j 3 --no-cache --no-write --no-progress-bar --no-table \
  -o "$RUNS/promptfoo/results.json"); echo "promptfoo exit=$?"
echo "promptfoo wall=$(( $(date +%s) - t0 ))s  -j 3" >> "$RUNS/timing.txt"
echo "累計花費 \$$(spent)"
bash "$AV_ROOT/lab/tools/home-diff.sh" check
python "$AV_ROOT/lab/tools/scrub-runs.py" ch37 && python "$AV_ROOT/lab/tools/scrub-runs.py" --check ch37
