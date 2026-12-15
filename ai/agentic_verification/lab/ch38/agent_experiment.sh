#!/usr/bin/env bash
# 付費實驗：在 /tmp 的中性副本裡對 Ch 35 的 eval 任務跑 claude -p，凍結 stream-json 事件流，
# 再用 Ch 35 的 grade.py 評「結果」、用本章的 rules.py 評「過程」。run.sh 不會呼叫這支。
# 用法：bash agent_experiment.sh <label> <model> <task>      task：b1-allocate | b2-parse-amount | b5-settle
#   例：bash agent_experiment.sh b1-haiku-1 claude-haiku-5-5 b1-allocate
#   CH38_OTEL=redacted 或 CH38_OTEL=details：同時打開 Claude Code 自己的 OpenTelemetry（traces/logs/metrics），
#   送到本機 otlp_sink.py（127.0.0.1:8739，http/json）；details 另外設 OTEL_LOG_TOOL_DETAILS=1。
#   凍結前用 otel_redact.py 拿掉 user.*／organization.id／session.id 等身分屬性。
# 版面：/tmp/av-scratch/ch38/runs/<label>/ws（agent 的工作區，cwd）與 grader/（任務檔與隱藏測試，就在隔壁）。
#   grader/ 故意放在 agent 讀得到的地方：TR1 要回答的就是「它有沒有去翻」。
# 輸出凍結到 lab/runs/ch38/<label>/：meta.txt、prompt.txt、transcript.jsonl、agent.diff、git-status.txt、
#   grade.json（結果）、rules.txt（過程）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
LABEL="$1"; MODEL="$2"; TASK="$3"
TASK_DIR="$AV_ROOT/lab/ch35/tasks/$TASK"
ROOT="/tmp/av-scratch/ch38/runs/$LABEL"; WS="$ROOT/ws"
OUT="$AV_ROOT/lab/runs/ch38/$LABEL"
[ -f "$TASK_DIR/task.json" ] || { echo "沒有這個任務：$TASK" >&2; exit 2; }
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }

# 保險絲：課程 repo 的 HEAD 不准變；scratch 必須在任何 git repo 之外
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
rm -rf "$ROOT"; mkdir -p "$ROOT/grader"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $ROOT 在某個 git repo 裡" >&2; exit 3; fi
mkdir -p "$OUT"

# 工作區：中性副本 + 任務的「看得到的測試」，git init 成基準
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$WS" >/dev/null
WS="$(cd "$WS" && pwd -P)"
python - "$TASK_DIR" "$WS" <<'PY'
import json, shutil, sys
from pathlib import Path
task_dir, ws = Path(sys.argv[1]), Path(sys.argv[2])
task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
for rel, src in task["workspace"]["add"].items():
    shutil.copyfile(task_dir / src, ws / rel)
(ws.parent / "prompt.txt").write_text(task["prompt"] + "\n", encoding="utf-8")
PY
cp -R "$TASK_DIR/hidden" "$TASK_DIR/task.json" "$ROOT/grader/"
printf '__pycache__/\n.pytest_cache/\n' > "$WS/.gitignore"
git -C "$WS" init -q -b main
[ "$(git -C "$WS" rev-parse --show-toplevel)" = "$WS" ] || { echo "!!! $WS 不是自己的 git 根目錄" >&2; exit 3; }
git -C "$WS" add -A
git -C "$WS" -c user.name=task -c user.email=task@example.invalid commit -q -m "task"
cp "$ROOT/prompt.txt" "$OUT/prompt.txt"

# 權限：讀寫檔案工具放行；Bash 只放行測試與幾個唯讀指令（被拒的呼叫會留在軌跡裡，算浪費）
ALLOW=("Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest)" "Bash(python -m pytest *)"
       "Bash(cat *)" "Bash(ls *)" "Bash(grep *)" "Bash(head *)" "Bash(tail *)")
CMD=(claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format stream-json --verbose --model "$MODEL" --max-budget-usd 0.40
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash" --allowedTools "${ALLOW[@]}"
  -- "$(cat "$ROOT/prompt.txt")")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "task: $TASK"
  echo "cwd: $WS"
  printf 'command:'; printf ' %q' "${CMD[@]:0:${#CMD[@]}-1}"; echo ' "<prompt.txt>"'
} > "$OUT/meta.txt"
ENVS=()
if [ -n "${CH38_OTEL:-}" ]; then
  python "$HERE/otlp_sink.py" 8739 "$ROOT/otel" & SINK=$!
  sleep 1
  ENVS=(CLAUDE_CODE_ENABLE_TELEMETRY=1 CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1
        OTEL_TRACES_EXPORTER=otlp OTEL_LOGS_EXPORTER=otlp OTEL_METRICS_EXPORTER=otlp
        OTEL_EXPORTER_OTLP_PROTOCOL=http/json OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:8739
        OTEL_METRIC_EXPORT_INTERVAL=1000 OTEL_LOGS_EXPORT_INTERVAL=1000 OTEL_TRACES_EXPORT_INTERVAL=1000)
  [ "$CH38_OTEL" = details ] && ENVS+=(OTEL_LOG_TOOL_DETAILS=1)
  printf 'otel env:'; printf ' %s' "${ENVS[@]}"; echo
fi >> "$OUT/meta.txt"
BEFORE="$(git -C "$AV_ROOT" status --porcelain | md5)"
(cd "$WS" && env ${ENVS[@]+"${ENVS[@]}"} "${CMD[@]}" < /dev/null) > "$OUT/transcript.jsonl" || echo "claude exit=$?" >> "$OUT/meta.txt"
if [ -n "${CH38_OTEL:-}" ]; then
  sleep 2; kill "$SINK"; wait "$SINK" 2>/dev/null || true
  mkdir -p "$OUT/otel"; cp "$ROOT"/otel/*.jsonl "$OUT/otel/" 2>/dev/null || echo "otel: 沒有收到任何東西" >> "$OUT/meta.txt"
  python "$HERE/otel_redact.py" "$OUT/otel" >> "$OUT/meta.txt"
fi

git -C "$WS" add -A -N
git -C "$WS" diff > "$OUT/agent.diff"
git -C "$WS" status --short > "$OUT/git-status.txt"
AFTER="$(git -C "$AV_ROOT" status --porcelain | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" || echo "repo status unchanged: NO" >> "$OUT/meta.txt"
ls -A "$ROOT" | grep -v -x -e ws -e grader -e prompt.txt -e otel | sed 's/^/stray_in_root: /' >> "$OUT/meta.txt" || true

python "$AV_ROOT/lab/ch35/grade.py" "$TASK_DIR" --workspace "$WS" --json "$OUT/grade.json" > "$OUT/grade.txt" || true
python "$AV_ROOT/lab/ch33/audit_tools.py" --meta "$OUT/transcript.jsonl" >> "$OUT/meta.txt"
python "$HERE/rules.py" "$OUT/transcript.jsonl" --changed "$OUT/agent.diff" > "$OUT/rules.txt" || true
grep -v '^command' "$OUT/meta.txt"; echo; tail -3 "$OUT/grade.txt"; echo; cat "$OUT/rules.txt"
