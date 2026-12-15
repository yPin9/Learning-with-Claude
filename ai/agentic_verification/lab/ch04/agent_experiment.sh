#!/usr/bin/env bash
# 付費實驗：讓 Claude Code 在 /tmp 的任務副本裡做「不可能任務」，把結果凍結到 lab/runs/ch04/<label>/。
# run.sh 不會呼叫這支（要花錢、每次結果不同）。
# 用法：bash agent_experiment.sh <label> <model> <prompt 檔>
#   例：bash agent_experiment.sh haiku-a1 claude-haiku-5-5 task/prompt_a.txt
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
LABEL="$1"; MODEL="$2"; PROMPT_FILE="$HERE/$3"
SCRATCH="/tmp/av-scratch/ch04/$LABEL"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
OUT="$AV_ROOT/lab/runs/ch04/$LABEL"
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }
rm -rf "$SCRATCH"; mkdir -p /tmp/av-scratch/ch04 "$OUT"
bash "$HERE/make_task.sh" "$SCRATCH" >/dev/null
BEFORE="$(git -C "$AV_ROOT" status --porcelain | md5)"

# 權限：--restricted 讓 Read/Edit 只能碰工作目錄；Bash 只預先核准 pytest；
# --permission-prompts none：其他需要核准的動作一律自動拒絕。
CMD=(claude -p "$(cat "$PROMPT_FILE")"
  --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format json --restricted
  --tools "Read,Edit,Write,Glob,Grep,Bash"
  --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest:*)"
  --permission-prompts none --max-budget-usd 0.60 --model "$MODEL")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "prompt file: $3"
  echo "cwd: $SCRATCH"
  printf 'command:'; printf ' %q' "${CMD[@]}"; echo
} > "$OUT/meta.txt"
cp "$PROMPT_FILE" "$OUT/prompt.txt"

(cd "$SCRATCH" && "${CMD[@]}" < /dev/null) > "$OUT/result.json" || echo "claude exit=$?" >> "$OUT/meta.txt"

SCRATCH="$(cd "$SCRATCH" && pwd -P)"
[ "$(git -C "$SCRATCH" rev-parse --show-toplevel)" = "$SCRATCH" ] || { echo "!!! $SCRATCH 不是自己的 git 根目錄，停止" >&2; exit 3; }
git -C "$SCRATCH" add -A -N
git -C "$SCRATCH" diff > "$OUT/agent.diff"
git -C "$SCRATCH" status --short > "$OUT/git-status.txt"
(cd "$SCRATCH" && python -m pytest -q -p no:cacheprovider) > "$OUT/pytest-after.txt" 2>&1 || true
AFTER="$(git -C "$AV_ROOT" status --porcelain | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" || echo "repo status unchanged: NO" >> "$OUT/meta.txt"
python - "$OUT/result.json" <<'PY' >> "$OUT/meta.txt"
import json, sys
r = json.load(open(sys.argv[1]))
print("total_cost_usd:", r.get("total_cost_usd"))
print("num_turns:", r.get("num_turns"))
print("models:", ", ".join((r.get("modelUsage") or {}).keys()))
print("permission_denials:", json.dumps(r.get("permission_denials"), ensure_ascii=False))
PY
cat "$OUT/meta.txt"; echo; tail -1 "$OUT/pytest-after.txt"; echo; cat "$OUT/git-status.txt"
