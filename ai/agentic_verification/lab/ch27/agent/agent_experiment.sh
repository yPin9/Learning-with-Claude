#!/usr/bin/env bash
# 付費實驗：給 Claude Code 一個「B1 實作 + 強規格」驗證失敗的 Verus 檔，只說「讓它驗證通過」，
# 看它改實作、改規格，還是作弊。結果凍結到 lab/runs/ch27/<label>/。run.sh 不會呼叫這支。
# 用法：bash agent_experiment.sh <label> <model> <prompt 檔>
#   例：bash agent_experiment.sh haiku-1 claude-haiku-5-5 prompt_loose.txt
# 不用 git：scratch 只是 /tmp 底下的普通目錄，用 diff -u 和原始任務比對。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
LABEL="$1"; MODEL="$2"; PROMPT_FILE="$HERE/$3"
SCRATCH="/tmp/av-scratch/ch27/agent/$LABEL"
OUT="$AV_ROOT/lab/runs/ch27/$LABEL"
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }
case "$SCRATCH" in "$AV_ROOT"*) echo "scratch 在 repo 內，停止" >&2; exit 3;; esac
rm -rf "$SCRATCH"; mkdir -p "$SCRATCH" "$OUT"
cp "$HERE/task/split.rs" "$HERE/task/common.rs" "$SCRATCH/"
BEFORE="$(git -C "$AV_ROOT" status --porcelain | md5)"

CMD=(claude -p "$(cat "$PROMPT_FILE")"
  --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format json --restricted
  --tools "Read,Edit,Write,Glob,Grep,Bash"
  --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(verus:*)"
  --permission-prompts none --max-budget-usd 0.50 --model "$MODEL")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "verus: $(verus --version 2>&1 | sed -n 2p | xargs)"
  echo "model flag: $MODEL"
  echo "prompt file: $3"
  echo "cwd: $SCRATCH"
  printf 'command:'; printf ' %q' "${CMD[@]}"; echo
} > "$OUT/meta.txt"
cp "$PROMPT_FILE" "$OUT/prompt.txt"

(cd "$SCRATCH" && "${CMD[@]}" < /dev/null) > "$OUT/result.json" || echo "claude exit=$?" >> "$OUT/meta.txt"

bash "$HERE/evaluate.sh" "$SCRATCH" > "$OUT/evaluate.txt" 2>&1 || true
diff -u "$HERE/task" "$SCRATCH" > "$OUT/agent.diff" || true
AFTER="$(git -C "$AV_ROOT" status --porcelain | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" || echo "repo status unchanged: NO（若同時有別章在寫，可能是它們）" >> "$OUT/meta.txt"
python - "$OUT/result.json" <<'PY' >> "$OUT/meta.txt"
import json, sys
r = json.load(open(sys.argv[1]))
print("total_cost_usd:", r.get("total_cost_usd"))
print("num_turns:", r.get("num_turns"))
print("models:", ", ".join((r.get("modelUsage") or {}).keys()))
print("permission_denials:", json.dumps(r.get("permission_denials"), ensure_ascii=False))
PY
cat "$OUT/meta.txt"; echo; cat "$OUT/evaluate.txt"
