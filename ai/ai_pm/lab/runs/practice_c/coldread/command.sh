#!/bin/sh
# 配方 P（BIBLE 第 4 節），只開 Read：冷讀者不需要寫檔。全新 context，工作目錄裡只有兩份文件。
# 作者實跑的工作目錄：/tmp/lab/aipm/practicec/work/coldread
R=ai/ai_pm/lab/runs/practice_c/coldread
cp $R/prd_r0.txt prd.md
cp $R/acceptance_r0.txt acceptance.md
claude -p "$(cat $R/prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 10 --output-format json --tools "Read" < /dev/null > output.json
