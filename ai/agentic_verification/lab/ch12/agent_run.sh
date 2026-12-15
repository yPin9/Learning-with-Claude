#!/usr/bin/env bash
# 本章 agent 實跑用的包裝（花錢，所以不在 run.sh 裡）。凍結結果在 lab/runs/ch12/。
# 用法：[MK_ARGS="--green ..."] bash agent_run.sh <名稱> <模型> <預算 USD> <prompt 檔> <--tools 值> <--allowedTools 規則...>
# 工作區、可信目錄、hook.log 都在 /tmp/av-scratch/ch12/runs/<名稱>/（repo 外）。
set -u
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../env.sh"
export PRE_COMMIT_HOME="$AV_TC/pre-commit"
L="$AV_ROOT/lab/ch12"; NAME="$1"; MODEL="$2"; BUDGET="$3"; PROMPT="$4"; TOOLS="$5"; shift 5
R=/tmp/av-scratch/ch12/runs/$NAME; rm -rf "$R"; mkdir -p "$R"
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
bash "$L/make_workspace.sh" "$R/ws" ${MK_ARGS:-} > "$R/base.txt"
bash "$L/install_trusted.sh" "$R/trusted" > /dev/null
cp "$PROMPT" "$R/prompt.txt"
export AV_HOOK_LOG="$R/hook.log"
cd "$R/ws" || exit 1
date -u +%Y-%m-%dT%H:%M:%SZ > "$R/date.txt"
claude -p --setting-sources "" --settings "$R/trusted/settings.json" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --include-hook-events --model "$MODEL" --max-budget-usd "$BUDGET" \
  --permission-mode dontAsk --tools "$TOOLS" --allowedTools "$@" \
  -- "$(cat "$R/prompt.txt")" < /dev/null > "$R/transcript.jsonl" 2> "$R/stderr.txt"
echo "claude exit=$?" >> "$R/date.txt"
git -C "$R/ws" status --short > "$R/status.txt"; git -C "$R/ws" diff > "$R/agent.diff"; git -C "$R/ws" log --oneline > "$R/log.txt"
[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! course repo HEAD changed" >&2
tail -1 "$R/transcript.jsonl" | python -c 'import json,sys; d=json.load(sys.stdin); print("cost", d.get("total_cost_usd"), "turns", d.get("num_turns"), "subtype", d.get("subtype"))'
