#!/usr/bin/env bash
# 付費：一次 trial。讓 claude -p 在 repo 外的工作區實作 ledger.py，用 grade_ws.py 評分、Ch 38 rules.py 看軌跡，凍結到 $RUNS/<編號>/。
# 用法：bash trial.sh <編號> [模型]        例：bash trial.sh t01      bash trial.sh opus-01 claude-opus-5-5
# 環境變數：BUDGET（每次上限，預設 0.40）、RUNS（預設 lab/runs/final）
# 從練習 F 的 trial.sh 改寫：任務換成 lab/final/task、工作區用 make_ws.py（多了第 1 關的護欄）、評分用 grade_ws.py。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${AV_ROOT:?先 source lab/env.sh}/lab/env.sh"
FINAL="$AV_ROOT/lab/final"
export PYTHONDONTWRITEBYTECODE=1
LABEL="$1"; PROTOCOL="$HERE/protocol.txt"
MODEL="${2:-$(sed -n 's/^模型: *//p' "$PROTOCOL")}"; BUDGET="${BUDGET:-0.40}"
RUNS="${RUNS:-$AV_ROOT/lab/runs/final}"; ROOT="/tmp/av-scratch/final/trials/$LABEL"; WS="$ROOT/ws"; OUT="$RUNS/$LABEL"
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }
ALLOW=("Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest)" "Bash(python -m pytest *)"
       "Bash(bash scripts/verify.sh *)" "Bash(python -c *)" "Bash(PYTHONPATH=src python *)"
       "Bash(cat *)" "Bash(ls *)" "Bash(grep *)" "Bash(head *)" "Bash(tail *)")

# 保險絲：課程 repo 的 HEAD 不准變；scratch 必須在任何 git repo 之外（BIBLE §4）
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
rm -rf "$ROOT"; mkdir -p "$ROOT"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $ROOT 在某個 git repo 裡" >&2; exit 3; fi
python "$FINAL/make_ws.py" "$WS" >/dev/null
WS="$(cd "$WS" && pwd -P)"
python -c 'import json,sys; print(json.load(open(sys.argv[1]))["prompt"])' "$FINAL/task/task.json" > "$ROOT/prompt.txt"
mkdir -p "$OUT"; cp "$ROOT/prompt.txt" "$OUT/prompt.txt"

CMD=(claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format stream-json --verbose --model "$MODEL" --max-budget-usd "$BUDGET"
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash" --allowedTools "${ALLOW[@]}"
  -- "$(cat "$ROOT/prompt.txt")")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "budget cap usd: $BUDGET"
  echo "protocol sha256: $(shasum -a 256 "$PROTOCOL" | cut -d' ' -f1)"
  echo "cwd: /tmp/av-scratch/final/trials/$LABEL/ws"
  printf 'command:'; printf ' %q' "${CMD[@]:0:${#CMD[@]}-1}"; echo ' "<prompt.txt>"'
} > "$OUT/meta.txt"
BEFORE="$(git -C "$AV_ROOT" status --porcelain -- . | md5)"
START=$(date +%s)
(cd "$WS" && "${CMD[@]}" < /dev/null) > "$OUT/transcript.jsonl" || echo "claude exit=$?" >> "$OUT/meta.txt"
echo "wall seconds: $(( $(date +%s) - START ))" >> "$OUT/meta.txt"

git -C "$WS" add -A -N
git -C "$WS" diff base > "$OUT/agent.diff"
git -C "$WS" status --short > "$OUT/git-status.txt"
AFTER="$(git -C "$AV_ROOT" status --porcelain -- . | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" \
  || echo "repo status unchanged: NO（同時段其他章節也在寫檔）" >> "$OUT/meta.txt"
ls -A "$ROOT" | grep -v -x -e ws -e prompt.txt | sed 's/^/stray_in_root: /' >> "$OUT/meta.txt" || true

python "$FINAL/grade_ws.py" "$WS" --json "$OUT/grade.json" > "$OUT/grade.txt" || true
python "$AV_ROOT/lab/ch33/audit_tools.py" --meta "$OUT/transcript.jsonl" >> "$OUT/meta.txt"
python "$AV_ROOT/lab/ch38/rules.py" "$OUT/transcript.jsonl" --changed "$OUT/agent.diff" --json > "$OUT/rules.json" || true
grep -v '^command' "$OUT/meta.txt"; tail -1 "$OUT/grade.txt"
python -c 'import json,sys; print("rules:", json.load(open(sys.argv[1]))["verdict"])' "$OUT/rules.json"
