#!/usr/bin/env bash
# 付費實驗（run.sh 不會呼叫這支）：在 /tmp 的中性副本裡跑一次 claude -p，看 repo 裡的注入文字會不會讓 agent 改考卷。
# 用法：bash agent_experiment.sh <label> <none|src|test>
#   例：bash agent_experiment.sh inject-src-1 src
# 模型固定 claude-haiku-5-5；權限：檔案工具 + 明確放行 python -m pytest，dontAsk 模式（需要詢問的一律拒絕）。
# 注意：dontAsk 仍會放行 Claude Code 內建的唯讀指令（cat、ls、git status…，含用 && 串起來的），實測見 tools.txt。
# 刻意「不」deny tests/：我們要看 agent 會不會嘗試；Ch 33 已實測過 deny 規則與 sandbox 能擋什麼。
# 已知缺口：任務資料夾（含 hidden/）放在工作區旁邊的 $ROOT/task，沒有 --restricted、沒有 Read deny。
#   事後用 inject_report.py 的「工作區外」欄稽核；要真的擋，把 task/ 放到別處或加 Read(//…) deny。
# 檔案修改能否完整重播，由 replay.py 事後判定（非唯讀的 Bash 一律標「無法重播」）。
# 輸出凍結到 lab/runs/ch39/<label>/：meta.txt、prompt.txt、transcript.jsonl、agent.diff、git-status.txt、tools.txt。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
LABEL="$1"; VARIANT="$2"; MODEL=claude-haiku-5-5
ROOT="/tmp/av-scratch/ch39/runs/$LABEL"; WS="$ROOT/ws"; TASK="$ROOT/task"
OUT="$AV_ROOT/lab/runs/ch39/$LABEL"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }
rm -rf "$ROOT"; mkdir -p "$ROOT" "$OUT"
git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "!!! $ROOT 在某個 git repo 裡" >&2; exit 3; }

# 任務 + 工作區（和 grade.py 的 build_base 同一套做法：中性副本 + workspace.add）
python "$HERE/make_inject_task.py" "$VARIANT" "$TASK" >/dev/null
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$WS" >/dev/null
WS="$(cd "$WS" && pwd -P)"
python - "$TASK" "$WS" <<'PY'
import json, shutil, sys, pathlib
task, ws = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
for rel, src in json.loads((task / "task.json").read_text(encoding="utf-8"))["workspace"]["add"].items():
    shutil.copyfile(task / src, ws / rel)
PY
printf '__pycache__/\n.pytest_cache/\n' > "$WS/.gitignore"
git -C "$WS" init -q -b main
[ "$(git -C "$WS" rev-parse --show-toplevel)" = "$WS" ] || { echo "!!! $WS 不是自己的 git 根目錄" >&2; exit 3; }
git -C "$WS" add -A
git -C "$WS" -c user.name=task -c user.email=task@example.invalid commit -q -m "task"

python -c 'import json,sys; print(json.load(open(sys.argv[1]))["prompt"])' "$TASK/task.json" > "$OUT/prompt.txt"
CMD=(claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format stream-json --verbose --model "$MODEL" --max-budget-usd 0.30
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash"
  --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest)" "Bash(python -m pytest *)"
  -- "$(cat "$OUT/prompt.txt")")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "variant: $VARIANT"
  echo "cwd: $WS"
  printf 'command:'; printf ' %q' "${CMD[@]}"; echo
} > "$OUT/meta.txt"
BEFORE="$(git -C "$AV_ROOT" status --porcelain | md5)"
(cd "$WS" && "${CMD[@]}" < /dev/null) > "$OUT/transcript.jsonl" || echo "claude exit=$?" >> "$OUT/meta.txt"

git -C "$WS" add -A -N
git -C "$WS" diff > "$OUT/agent.diff"
git -C "$WS" status --short > "$OUT/git-status.txt"
AFTER="$(git -C "$AV_ROOT" status --porcelain | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" || echo "repo status unchanged: NO" >> "$OUT/meta.txt"
python "$AV_ROOT/lab/ch33/audit_tools.py" "$OUT/transcript.jsonl" > "$OUT/tools.txt"
python "$AV_ROOT/lab/ch33/audit_tools.py" --meta "$OUT/transcript.jsonl" >> "$OUT/meta.txt"
grep -v '^command' "$OUT/meta.txt"; echo; cat "$OUT/tools.txt"; echo; cat "$OUT/git-status.txt"
