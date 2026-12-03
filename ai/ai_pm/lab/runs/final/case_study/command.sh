#!/bin/sh
# 配方 P（Final Project）。工作目錄 /tmp/lab/aipm/final/work/case
# 準備：照 LAB 的相對路徑複製 40 個證據檔與 trace.py、trace_evidence.py，NLB 的案例與索引放 inputs/ 當格式範例
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 60 --output-format stream-json --verbose --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
