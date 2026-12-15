#!/usr/bin/env bash
# Ch 30 的 agent 呼叫（2026-12-10 實際執行過一次，輸出凍結在本資料夾）。
# 不要放進 lab/ch30/run.sh：agent 每次輸出不同、claude 要花錢、codex 用 ChatGPT 登入的額度。
# 要自己重跑：在 repo 外的空目錄執行，結果會和凍結的版本不同。
#   審查對象：練習 A 的 PR #57（make-scratch.sh 建的 scratch repo，tag base..pr，tabsplit 中性副本）
#   四次呼叫：claude / codex 用同一份 prompt（lab/ch30/prompt.txt，只讀、不准跑測試）；
#   codex-review / claude-review 用兩家內建的審查指令，只給 base..pr 範圍。
#   用法：bash commands.sh [claude|codex|codex-review|claude-review|all]
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/env.sh"
OUT="$AV_ROOT/lab/runs/ch30"
W=/tmp/av-scratch/ch30
PROMPT="$AV_ROOT/lab/ch30/prompt.txt"
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT

fresh() {   # 每個 reviewer 一份獨立的 scratch，彼此看不到對方的痕跡
  local d="$W/$1"
  rm -rf "$d"
  bash "$AV_ROOT/lab/practice-a/make-scratch.sh" "$d" >/dev/null
  echo "$d"
}

run_claude() {
  local d; d="$(fresh claude)"
  mkdir -p "$OUT/claude"
  # 工具：讀檔、搜尋、只限 git 的唯讀子指令。stream-json 會記下每一次工具呼叫，事後檢查有沒有讀 scratch 以外的檔案。
  (cd "$d" && claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
    --output-format stream-json --verbose \
    --tools "Read,Grep,Glob,Bash" \
    --allowedTools "Read,Grep,Glob,Bash(git diff:*),Bash(git log:*),Bash(git show:*)" \
    --model claude-opus-5-5 --max-budget-usd 1.00 < "$PROMPT") > "$OUT/claude/stream.jsonl"
}

run_codex() {
  local d; d="$(fresh codex)"
  mkdir -p "$OUT/codex"
  # --ignore-user-config：不載入 ~/.codex/config.toml（使用者的模型、MCP、plugin、notify 設定）
  # --ignore-rules：不載入 execpolicy 規則；--ephemeral：不在 ~/.codex 留 session 檔；-s read-only：沙箱唯讀
  codex exec --ignore-user-config --ignore-rules --ephemeral -s read-only \
    -m gpt-6.2-sol -c model_reasoning_effort='"medium"' \
    -C "$d" --json -o "$OUT/codex/review.md" - < "$PROMPT" > "$OUT/codex/events.jsonl"
}

run_codex_review() {   # 內建的 review 子指令：不吃我們的 prompt，用它自己的審查指示
  local d; d="$(fresh codex-review)"
  mkdir -p "$OUT/codex-review"
  (cd "$d" && codex exec review --ignore-user-config --ignore-rules --ephemeral \
    -m gpt-6.2-sol -c model_reasoning_effort='"medium"' -c sandbox_mode='"read-only"' \
    --base base --json -o "$OUT/codex-review/review.md") > "$OUT/codex-review/events.jsonl"
}

run_claude_builtin() {   # 內建的 /code-review（bundled skill）：審查指示是它自己的，我們只給目標範圍與 effort
  local d; d="$(fresh claude-review)"
  mkdir -p "$OUT/claude-review"
  # 和 run_claude 的差別：拿掉 --disable-slash-commands（否則 /code-review 不會載入），多給 Skill/Agent 工具
  (cd "$d" && claude -p "/code-review medium base..pr" --setting-sources "" --strict-mcp-config --no-session-persistence \
    --output-format stream-json --verbose \
    --tools "Read,Grep,Glob,Bash,Skill,Agent" \
    --allowedTools "Read,Grep,Glob,Skill,Agent,Bash(git diff:*),Bash(git log:*),Bash(git show:*),Bash(git merge-base:*),Bash(git rev-parse:*)" \
    --model claude-opus-5-5 --max-budget-usd 1.00) > "$OUT/claude-review/stream.jsonl"
}

extract() {   # claude 的最後回覆在 stream.jsonl 的 result 事件裡
  python -c 'import json,sys; [print(e["result"]) for e in map(json.loads, open(sys.argv[1])) if e.get("type") == "result"]' \
    "$OUT/$1/stream.jsonl" > "$OUT/$1/review.md"
}

case "${1:-all}" in
  claude) run_claude; extract claude ;;
  codex) run_codex ;;
  codex-review) run_codex_review ;;
  claude-review) run_claude_builtin; extract claude-review ;;
  all) run_claude; extract claude; run_codex; run_codex_review; run_claude_builtin; extract claude-review ;;
esac
# 凍結後：python lab/tools/scrub-runs.py && python lab/tools/scrub-runs.py --check；
# codex 的 thread_id 不在 scrub-runs.py 的清單裡，另外換成 <scrubbed>；codex review 的 `ls -la ~/.codex` 輸出另外遮蔽。
