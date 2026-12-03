#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part03/work/ch15_validation/main
cp ai/ai_pm/lab/artifacts/starter-card.md starter-card.md
cp ai/ai_pm/lab/artifacts/problem-statement.md problem-statement.md
cp ai/ai_pm/lab/artifacts/insights.md insights.md
cp ai/ai_pm/lab/artifacts/options.md options.md
cp ai/ai_pm/lab/artifacts/prioritization.md prioritization.md
cp ai/ai_pm/lab/runs/ch13_options/key_numbers_excerpt.md key_numbers_excerpt.md
cp ai/ai_pm/lab/runs/ch12_insights/baseline_excerpt.json baseline_excerpt.json
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 12 --output-format json --tools "Read,Write,Edit,Bash,Skill" < /dev/null > output.json
