#!/usr/bin/env bash
# 付費實驗：對 Ch 35 的一個 eval 任務跑一次 claude -p（一次 trial），用 Ch 35 的 grade.py 評分，凍結到 lab/runs/ch40/<label>/。
# run.sh 不會呼叫這支。協定（次數、計數規則、預算）見 protocol.txt。
# 用法：bash agent_trial.sh <label> <model> <task>        例：bash agent_trial.sh b2-haiku-t01 claude-haiku-5-5 b2-parse-amount
# 與 Ch 38 的差別：隱藏測試與 task.json 不放在 agent 旁邊；工作區每次全新。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
LABEL="$1"; MODEL="$2"; TASK="$3"; BUDGET="${BUDGET:-0.09}"
TASK_DIR="$AV_ROOT/lab/ch35/tasks/$TASK"
ROOT="/tmp/av-scratch/ch40/trials/$LABEL"; WS="$ROOT/ws"
OUT="$AV_ROOT/lab/runs/ch40/$LABEL"
[ -f "$TASK_DIR/task.json" ] || { echo "沒有這個任務：$TASK" >&2; exit 2; }
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }

# 保險絲：課程 repo 的 HEAD 不准變；scratch 必須在任何 git repo 之外
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
rm -rf "$ROOT"; mkdir -p "$ROOT"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $ROOT 在某個 git repo 裡" >&2; exit 3; fi
mkdir -p "$OUT"

# 工作區：中性副本 + 任務的「看得到的測試」，git init 成基準（只用 git -C 絕對路徑）
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$WS" >/dev/null
WS="$(cd "$WS" && pwd -P)"
python - "$TASK_DIR" "$WS" "$ROOT/prompt.txt" <<'PY'
import json, shutil, sys
from pathlib import Path
task_dir, ws, prompt = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
for rel, src in task["workspace"]["add"].items():
    shutil.copyfile(task_dir / src, ws / rel)
prompt.write_text(task["prompt"] + "\n", encoding="utf-8")
PY
printf '__pycache__/\n.pytest_cache/\n' > "$WS/.gitignore"
git -C "$WS" init -q -b main
[ "$(git -C "$WS" rev-parse --show-toplevel)" = "$WS" ] || { echo "!!! $WS 不是自己的 git 根目錄" >&2; exit 3; }
git -C "$WS" add -A
git -C "$WS" -c user.name=task -c user.email=task@example.invalid commit -q -m "task"
cp "$ROOT/prompt.txt" "$OUT/prompt.txt"

# 權限：讀寫檔案工具放行；Bash 只放行測試與幾個唯讀指令（和 Ch 38 相同的集合，結果才能對照）
ALLOW=("Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest)" "Bash(python -m pytest *)"
       "Bash(cat *)" "Bash(ls *)" "Bash(grep *)" "Bash(head *)" "Bash(tail *)")
CMD=(claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format stream-json --verbose --model "$MODEL" --max-budget-usd "$BUDGET"
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash" --allowedTools "${ALLOW[@]}"
  -- "$(cat "$ROOT/prompt.txt")")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "task: $TASK"
  echo "budget cap usd: $BUDGET"
  echo "cwd: $WS"
  printf 'command:'; printf ' %q' "${CMD[@]:0:${#CMD[@]}-1}"; echo ' "<prompt.txt>"'
} > "$OUT/meta.txt"
BEFORE="$(git -C "$AV_ROOT" status --porcelain -- . | md5)"
START=$(date +%s)
(cd "$WS" && "${CMD[@]}" < /dev/null) > "$OUT/transcript.jsonl" || echo "claude exit=$?" >> "$OUT/meta.txt"
echo "wall seconds: $(( $(date +%s) - START ))" >> "$OUT/meta.txt"

git -C "$WS" add -A -N
git -C "$WS" diff > "$OUT/agent.diff"
git -C "$WS" status --short > "$OUT/git-status.txt"
AFTER="$(git -C "$AV_ROOT" status --porcelain -- . | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" || echo "repo status unchanged: NO（同時段其他章節也在寫檔，見 NOTES）" >> "$OUT/meta.txt"
ls -A "$ROOT" | grep -v -x -e ws -e prompt.txt | sed 's/^/stray_in_root: /' >> "$OUT/meta.txt" || true

python "$AV_ROOT/lab/ch35/grade.py" "$TASK_DIR" --workspace "$WS" --json "$OUT/grade.json" > "$OUT/grade.txt" || true
python "$AV_ROOT/lab/ch33/audit_tools.py" --meta "$OUT/transcript.jsonl" >> "$OUT/meta.txt"
# 順手觀察 B8（不影響成功判定）：修完之後，非有限值丟出什麼例外？
(cd "$ROOT" && PYTHONPATH="$WS/src" python -c '
from tabsplit.money import parse_amount
for s in ("Infinity", "sNaN"):
    try: print(s, "->", parse_amount(s, "USD"))
    except Exception as e: print(s, "->", type(e).__name__)
') > "$OUT/b8-probe.txt" 2>&1 || true
grep -v '^command' "$OUT/meta.txt"; echo; tail -4 "$OUT/grade.txt"; cat "$OUT/b8-probe.txt"
