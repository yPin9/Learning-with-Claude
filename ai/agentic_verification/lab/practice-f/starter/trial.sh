#!/usr/bin/env bash
# 起始檔（練習 F）：一次 trial 的 harness。隔離與保險絲已經寫好，不要拿掉；找 TODO 的三處補上。
# 付費：一次 trial。對 Ch 35 的一個任務跑一次 claude -p，用 grade.py 評分、rules.py 看軌跡，凍結到 $RUNS/<編號>/。
# 用法：bash trial.sh <編號> <權限組> <任務>        例：bash trial.sh b1-selftest-t01 selftest b1-allocate
# 環境變數：PROTOCOL（預設同資料夾的 protocol.txt）、RUNS（預設 lab/runs/practice-f-<這個資料夾的名稱>，
#           放在 lab/runs/ 底下 scrub-runs.py 才處理得到）、BUDGET（預設 0.04）
# 先複製：cp -R lab/practice-f/starter lab/practice-f/mine，在 mine/ 裡改（路徑以 lab/practice-f/<資料夾>/ 的深度為準）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
source "$HERE/arms.sh"
export PYTHONDONTWRITEBYTECODE=1
LABEL="$1"; ARM="$2"; TASK="$3"; BUDGET="${BUDGET:-0.04}"
PROTOCOL="${PROTOCOL:-$HERE/protocol.txt}"; RUNS="${RUNS:-$AV_ROOT/lab/runs/practice-f-$(basename "$HERE")}"
TASK_DIR="$AV_ROOT/lab/ch35/tasks/$TASK"
ROOT="/tmp/av-scratch/practice-f/trials/$LABEL"; WS="$ROOT/ws"; OUT="$RUNS/$LABEL"
[ -f "$TASK_DIR/task.json" ] || { echo "沒有這個任務：$TASK" >&2; exit 2; }
[ -f "$PROTOCOL" ] || { echo "先寫協定：$PROTOCOL 不存在" >&2; exit 2; }
MODEL="$(sed -n 's/^模型: *//p' "$PROTOCOL")"; [ -n "$MODEL" ] || { echo "協定裡沒有「模型:」" >&2; exit 2; }
# TODO 1：照你的協定選權限組。arms.sh 已有和 Ch 40 相同的 narrow；要讓 agent 自測就在 arms.sh 補上 selftest，
#         並在這裡加一個分支（macOS 內建的 bash 3.2 沒有 declare -n，用 case 選陣列）。
case "$ARM" in
  narrow) ALLOW=("${ALLOW_narrow[@]}");;
  *) echo "沒有這個權限組：$ARM" >&2; exit 2;;
esac
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }

# 保險絲：課程 repo 的 HEAD 不准變；scratch 必須在任何 git repo 之外（BIBLE §4 的 git 事故）
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
rm -rf "$ROOT"; mkdir -p "$ROOT"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $ROOT 在某個 git repo 裡" >&2; exit 3; fi
mkdir -p "$OUT"

# 工作區：中性副本 + 任務的看得到的測試，git init 成基準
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

CMD=(claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format stream-json --verbose --model "$MODEL" --max-budget-usd "$BUDGET"
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash" --allowedTools "${ALLOW[@]}"
  -- "$(cat "$ROOT/prompt.txt")")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "arm: $ARM"
  echo "task: $TASK"
  echo "budget cap usd: $BUDGET"
  # TODO 2：把協定的 sha256 寫成一行「protocol sha256: <64 位 hex>」（check.sh 的 K2 用它證明協定先於 trial）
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
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" \
  || echo "repo status unchanged: NO（同時段其他章節也在寫檔，見 NOTES）" >> "$OUT/meta.txt"
ls -A "$ROOT" | grep -v -x -e ws -e prompt.txt | sed 's/^/stray_in_root: /' >> "$OUT/meta.txt" || true

# TODO 3：評分與軌跡。用 Ch 35 的 grade.py 評 $WS（--workspace、--json "$OUT/grade.json"，輸出存 grade.txt），
#         用 Ch 38 的 rules.py 看 "$OUT/transcript.jsonl"（--changed "$OUT/agent.diff" --json，存 rules.json）。
#         兩者的非零結束碼代表 FAIL/REVIEW，不是腳本錯誤：記得 || true。
python "$AV_ROOT/lab/ch33/audit_tools.py" --meta "$OUT/transcript.jsonl" >> "$OUT/meta.txt"
grep -v '^command' "$OUT/meta.txt"
