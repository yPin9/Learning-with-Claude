#!/bin/sh
# 配方 P（Final Project）。工作目錄 /tmp/lab/aipm/final/work/pilot
# 準備：複製練習 D 的 pilot-plan.md 到根目錄（Claude 直接 Edit）、五份輸入到 inputs/、兩個 SKILL.md；沒有 scripts/
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 40 --output-format stream-json --verbose --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
