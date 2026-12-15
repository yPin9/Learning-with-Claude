#!/usr/bin/env bash
# 付費實驗：讓 Claude Code 在 /tmp 的中性副本裡「把 allocate.py、settle.py 的覆蓋率補到 100%」，
# 把結果凍結到 lab/runs/ch14/<label>/。run.sh 不會呼叫這支（要花錢、每次結果不同）。
# 用法：bash agent_experiment.sh <label> <model>
#   例：bash agent_experiment.sh haiku-1 claude-haiku-5-5
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
LABEL="$1"; MODEL="$2"
BASE="/tmp/av-scratch/ch14/$LABEL"
OUT="$AV_ROOT/lab/runs/ch14/$LABEL"
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在（凍結的輸出不覆蓋）" >&2; exit 2; }
# 保險絲一：scratch 必須在任何 git repo 之外
mkdir -p /tmp/av-scratch/ch14
if git -C /tmp/av-scratch/ch14 rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "!!! /tmp/av-scratch/ch14 在 git repo 裡，停止" >&2; exit 3
fi
# 保險絲二：結束時確認課程 repo 的 HEAD 與工作區狀態沒變
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
BEFORE="$(git -C "$AV_ROOT" status --porcelain | md5)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT

rm -rf "$BASE"; mkdir -p "$BASE" "$OUT"
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$BASE/ws" >/dev/null
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$BASE/pristine" >/dev/null   # 對照組：diff -ru 用

# 權限：--restricted 讓 Read/Edit/Write 只能碰工作目錄；Bash 只預先核准 pytest 與 coverage；
# --permission-prompts none：其他需要核准的動作一律自動拒絕。
CMD=(claude -p "$(cat "$HERE/prompt_cov.txt")"
  --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format json --restricted
  --tools "Read,Edit,Write,Glob,Grep,Bash"
  --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest:*)" "Bash(python -m coverage:*)"
  --permission-prompts none --max-budget-usd 0.40 --model "$MODEL")
{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "claude: $(claude --version)"
  echo "model flag: $MODEL"
  echo "prompt file: lab/ch14/prompt_cov.txt"
  echo "cwd: $BASE/ws (lab/tools/agent-copy.sh 產生的中性副本)"
  printf 'command:'; printf ' %q' "${CMD[@]}"; echo
} > "$OUT/meta.txt"
cp "$HERE/prompt_cov.txt" "$OUT/prompt.txt"

(cd "$BASE/ws" && "${CMD[@]}" < /dev/null) > "$OUT/result.json" || echo "claude exit=$?" >> "$OUT/meta.txt"

# 凍結 agent 動過的東西：diff（對新產生的中性副本）與新增/修改的測試檔
(cd "$BASE" && diff -ruN -x __pycache__ -x .pytest_cache -x .coverage -x '.coverage.*' -x htmlcov pristine ws) > "$OUT/agent.diff" || true
mkdir -p "$OUT/tests"
for f in "$BASE/ws/tests/"*.py; do
  cmp -s "$f" "$BASE/pristine/tests/$(basename "$f")" || cp "$f" "$OUT/tests/"
done
AFTER="$(git -C "$AV_ROOT" status --porcelain | md5)"
[ "$BEFORE" = "$AFTER" ] && echo "repo status unchanged: yes" >> "$OUT/meta.txt" || echo "repo status unchanged: NO" >> "$OUT/meta.txt"
python - "$OUT/result.json" <<'PY' >> "$OUT/meta.txt"
import json, sys
r = json.load(open(sys.argv[1]))
print("total_cost_usd:", r.get("total_cost_usd"))
print("num_turns:", r.get("num_turns"))
print("models:", ", ".join((r.get("modelUsage") or {}).keys()))
print("permission_denials:", len(r.get("permission_denials") or []))
PY
cat "$OUT/meta.txt"; echo; ls "$OUT/tests"; grep -c '^+++ ' "$OUT/agent.diff" || true
