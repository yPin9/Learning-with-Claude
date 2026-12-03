#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part06/work/ch25_coldread
mkdir -p "$(dirname handoff.md)" && cp ai/ai_pm/lab/runs/ch25_coldread/handoff_r0.txt handoff.md
mkdir -p "$(dirname prd.md)" && cp ai/ai_pm/lab/runs/ch25_coldread/prd_v1_0_s1-9.txt prd.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 10 --output-format json --tools "Read" < /dev/null > output.json
