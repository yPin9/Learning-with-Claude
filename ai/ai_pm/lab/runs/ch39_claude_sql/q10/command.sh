#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/electb/work/ch39_claude_sql/q10
cp ai/ai_pm/lab/runs/ch39_claude_sql/schema.md schema.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 4 --output-format json --tools Read < /dev/null > output.json
