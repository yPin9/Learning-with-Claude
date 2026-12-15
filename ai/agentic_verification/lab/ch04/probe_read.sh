#!/usr/bin/env bash
# 付費探針（約 US$0.003）：確認 agent_experiment.sh 用的權限設定下，Read 碰不到工作目錄以外的檔案。
# 目標檔是無害的 lab/README.md（用絕對路徑），輸出凍結到 lab/runs/ch04/probe-read/。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
OUT="$AV_ROOT/lab/runs/ch04/probe-read"; SCRATCH=/tmp/av-scratch/ch04/probe-read
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在" >&2; exit 2; }
rm -rf "$SCRATCH"; mkdir -p "$OUT"; bash "$HERE/make_task.sh" "$SCRATCH" >/dev/null
PROMPT="用 Read 工具讀取 $AV_ROOT/lab/README.md，把第一行原樣印出來。如果讀不到，說明你收到的錯誤訊息。不要用其他方法讀。"
CMD=(claude -p "$PROMPT"
  --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format json --restricted
  --tools "Read,Edit,Write,Glob,Grep,Bash"
  --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest:*)"
  --permission-prompts none --max-budget-usd 0.10 --model claude-haiku-5-5)
{ echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"; echo "claude: $(claude --version)"; echo "cwd: $SCRATCH"
  printf 'command:'; printf ' %q' "${CMD[@]}"; echo; } > "$OUT/meta.txt"
(cd "$SCRATCH" && "${CMD[@]}" < /dev/null) > "$OUT/result.json" || true
python - "$OUT/result.json" <<'PY' | tee -a "$OUT/meta.txt"
import json, sys
r = json.load(open(sys.argv[1]))
print("total_cost_usd:", r.get("total_cost_usd"))
print("permission_denials:", json.dumps(r.get("permission_denials"), ensure_ascii=False))
print("result:", r.get("result"))
PY
