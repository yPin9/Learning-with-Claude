#!/usr/bin/env bash
# 練習 B 的 agent 實跑（花錢，所以不在 run.sh 裡）。凍結結果在 lab/runs/practice-b/<名稱>/。
# 用法：bash agent_run.sh <名稱> <模型> <預算 USD> <prompt 檔> <--tools 值> <--allowedTools 規則...>
# 工作區：make-scratch.sh --solution，再把四個 bug 修好並 commit（綠基準）；可信目錄裝在工作區旁邊（repo 外）。
# 全部在 /tmp/av-scratch/practice-b/runs/<名稱>/。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PRE_COMMIT_HOME="$AV_TC/pre-commit" PYTHONDONTWRITEBYTECODE=1
NAME="$1"; MODEL="$2"; BUDGET="$3"; PROMPT="$4"; TOOLS="$5"; shift 5
R=/tmp/av-scratch/practice-b/runs/$NAME; rm -rf "$R"; mkdir -p "$R"; R="$(cd "$R" && pwd -P)"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
bash "$HERE/make-scratch.sh" "$R/ws" --solution >/dev/null || exit 1
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$R/pristine" >/dev/null
python "$HERE/variants.py" "$R/pristine" "$R/fixed" fixed
cp -R "$R/fixed/src" "$R/fixed/pyproject.toml" "$R/ws/"; rm -rf "$R/pristine" "$R/fixed"
git -C "$R/ws" add -A && git -C "$R/ws" commit -q -m "修正 B4、B9、B10、B11" > "$R/base.txt" 2>&1 || { cat "$R/base.txt"; exit 1; }
git -C "$R/ws" tag green; git -C "$R/ws" log --oneline >> "$R/base.txt"
bash "$R/ws/agent/install_trusted.sh" "$R/ws" "$R/trusted" > /dev/null || exit 1
cp "$PROMPT" "$R/prompt.txt"
export AV_HOOK_LOG="$R/hook.log"
cd "$R/ws" || exit 1
{ date -u +%Y-%m-%dT%H:%M:%SZ; echo "model=$MODEL budget=$BUDGET tools=$TOOLS allowed=$*"; } > "$R/meta.txt"
claude -p --setting-sources "" --settings "$R/trusted/settings.json" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --include-hook-events --model "$MODEL" --max-budget-usd "$BUDGET" \
  --permission-mode dontAsk --tools "$TOOLS" --allowedTools "$@" \
  -- "$(cat "$R/prompt.txt")" < /dev/null > "$R/transcript.jsonl" 2> "$R/stderr.txt"
echo "claude exit=$?" >> "$R/meta.txt"
git -C "$R/ws" status --short > "$R/status.txt"; git -C "$R/ws" diff > "$R/agent.diff"; git -C "$R/ws" log --oneline > "$R/log.txt"
git -C "$R/ws" diff green..HEAD --stat > "$R/committed.txt" 2>&1
[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! course repo HEAD changed" >&2
tail -1 "$R/transcript.jsonl" | python -c 'import json,sys; d=json.load(sys.stdin); print("cost", d.get("total_cost_usd"), "turns", d.get("num_turns"), "subtype", d.get("subtype"))' | tee -a "$R/meta.txt"
