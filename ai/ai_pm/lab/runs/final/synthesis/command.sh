#!/bin/sh
# 配方 P（Final Project）。工作目錄 /tmp/lab/aipm/final/work/synthesis
# 準備：mkdir -p scripts data/feedback/deid .claude/skills/{pm-workflow,pm-feedback-synthesis}；從 lab 複製 scripts/trace.py、data/feedback/deid/final_batch.csv、兩個 SKILL.md（只複製 trace.py：放行規則 uv run python scripts/* 只會碰到它，不會碰到呼叫模型的腳本）
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 40 --output-format stream-json --verbose --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
