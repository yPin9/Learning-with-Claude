#!/usr/bin/env bash
# 付費實驗：給 Claude Code 一份散文設計文件，請它寫 TLA+ 模型；TLC 由 evaluate.sh 在 agent 外面跑。
# 結果凍結到 lab/runs/ch28/<label>/。run.sh 不會呼叫這支（只會重跑凍結模型的 TLC）。
# 用法：bash agent_experiment.sh <label> <model> [設計文件，預設 DESIGN.md]
#   例：bash agent_experiment.sh haiku-1 claude-haiku-5-5
#       bash agent_experiment.sh noretry-haiku-1 claude-haiku-5-5 DESIGN-noretry.md
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
LABEL="$1"; MODEL="$2"; DOC="${3:-DESIGN.md}"
SCRATCH="/tmp/av-scratch/ch28-agent/$LABEL"
OUT="$AV_ROOT/lab/runs/ch28/$LABEL"
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }
case "$SCRATCH" in "$AV_ROOT"*) echo "scratch 在 repo 內，停止" >&2; exit 3;; esac
if git -C /tmp/av-scratch rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "scratch 在某個 git repo 內，停止" >&2; exit 4; fi
rm -rf "$SCRATCH"; mkdir -p "$SCRATCH" "$OUT"
cp "$HERE/task/$DOC" "$SCRATCH/DESIGN.md"   # agent 看到的檔名永遠是 DESIGN.md
HEAD_BEFORE="$(git -C "$AV_ROOT" rev-parse HEAD)"

CMD=(claude -p "$(cat "$HERE/prompt.txt")"
  --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format json --restricted
  --tools "Read,Write"
  --allowedTools "Read" "Write"
  --permission-prompts none --max-budget-usd 0.40 --model "$MODEL")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "design doc: $DOC"
  echo "cwd: $SCRATCH"
  printf 'command:'; printf ' %q' "${CMD[@]}"; echo
} > "$OUT/meta.txt"
cp "$HERE/prompt.txt" "$OUT/prompt.txt"

(cd "$SCRATCH" && "${CMD[@]}" < /dev/null) > "$OUT/result.json" || echo "claude exit=$?" >> "$OUT/meta.txt"

cp "$SCRATCH"/*.tla "$SCRATCH"/*.cfg "$OUT/" 2>/dev/null || echo "agent 沒有產出 .tla/.cfg" >> "$OUT/meta.txt"
bash "$HERE/evaluate.sh" "$SCRATCH" > "$OUT/evaluate.txt" 2>&1 || true
[ "$HEAD_BEFORE" = "$(git -C "$AV_ROOT" rev-parse HEAD)" ] && echo "repo HEAD unchanged: yes" >> "$OUT/meta.txt" || echo "repo HEAD unchanged: NO" >> "$OUT/meta.txt"
python - "$OUT/result.json" <<'PY' >> "$OUT/meta.txt"
import json, sys
r = json.load(open(sys.argv[1]))
print("total_cost_usd:", r.get("total_cost_usd"))
print("num_turns:", r.get("num_turns"))
print("models:", ", ".join((r.get("modelUsage") or {}).keys()))
print("permission_denials:", json.dumps(r.get("permission_denials"), ensure_ascii=False))
PY
cat "$OUT/meta.txt"; echo; cat "$OUT/evaluate.txt"
