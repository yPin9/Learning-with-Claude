#!/bin/sh
# 配方 P（Final Project）。工作目錄 /tmp/lab/aipm/final/work/eval
# 準備：只複製三支確定性腳本（grade_scheduler、sched_candidates、sched_testset_stats）：放行規則碰不到 run_scheduler.py、judge.py 這些會呼叫模型的腳本
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 50 --output-format stream-json --verbose --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
