#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part03/work/ch12_insights/main
cp ai/ai_pm/lab/data/feedback/deid/batch1.csv batch1.csv
cp ai/ai_pm/lab/artifacts/themes.md themes.md
cp ai/ai_pm/lab/runs/ch12_insights/baseline_excerpt.json baseline_excerpt.json
cp ai/ai_pm/lab/scripts/trace.py trace.py
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 20 --output-format json --tools "Read,Write,Edit,Bash,Skill" < /dev/null > output.json
