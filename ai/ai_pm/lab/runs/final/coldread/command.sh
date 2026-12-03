#!/bin/sh
# 配方 P（Final Project）。工作目錄 /tmp/lab/aipm/final/work/coldread
# 準備：只放 artifacts/final/prd.md（v1.2 定稿）
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 30 --output-format stream-json --verbose --tools "Read" < /dev/null > output.jsonl
