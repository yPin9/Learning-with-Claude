#!/bin/sh
# 配方 P（BIBLE 第 4 節，含 2026-12-03 起的權限旗標）。在乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/practiceb/work/options
cp ai/ai_pm/lab/artifacts/practice-b/problem-statement.md problem-statement.md
cp ai/ai_pm/lab/artifacts/practice-b/poc-report.md poc-report.md
cp ai/ai_pm/lab/artifacts/practice-a/themes.md themes.md
cp ai/ai_pm/lab/runs/practice_b/options/rubric.md rubric.md
cp ai/ai_pm/lab/runs/practice_b/options/cost-excerpt.md cost-excerpt.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 12 --output-format json --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
