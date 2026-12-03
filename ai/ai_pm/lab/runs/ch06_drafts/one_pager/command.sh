#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part01/work/ch06_drafts/one_pager
cp ai/ai_pm/lab/artifacts/starter-card.md starter-card.md
cp ai/ai_pm/lab/artifacts/themes.md themes.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 8 --output-format json --tools "Read,Write,Edit,Bash,Skill" < /dev/null > output.json
