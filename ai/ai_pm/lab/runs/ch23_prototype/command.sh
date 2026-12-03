#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part06/work/ch23_prototype
mkdir -p "$(dirname README.md)" && cp ai/ai_pm/lab/artifacts/prototype/README.md README.md
mkdir -p "$(dirname fixtures.json)" && cp ai/ai_pm/lab/artifacts/prototype/fixtures.json fixtures.json
mkdir -p "$(dirname prd.md)" && cp ai/ai_pm/lab/artifacts/prd.md prd.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 20 --output-format json --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
