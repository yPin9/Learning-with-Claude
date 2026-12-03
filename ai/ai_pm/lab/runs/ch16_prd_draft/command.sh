#!/bin/sh
# 配方 P（BIBLE 第 4 節，含 2026-12-03 起的權限旗標）。在一個乾淨的工作目錄裡跑；
# 工作目錄裡只有下面複製進去的檔案（prompt.md 只經由 -p 傳入，不放進工作目錄）。
# 作者實跑的工作目錄：/tmp/lab/aipm/part04/work/ch16_prd_draft/main
cp ai/ai_pm/lab/artifacts/one-pager.md one-pager.md
cp ai/ai_pm/lab/artifacts/problem-statement.md problem-statement.md
cp ai/ai_pm/lab/artifacts/insights.md insights.md
cp ai/ai_pm/lab/artifacts/options.md options.md
cp ai/ai_pm/lab/artifacts/prioritization.md prioritization.md
cp ai/ai_pm/lab/artifacts/prioritization.csv prioritization.csv
cp ai/ai_pm/lab/artifacts/cost-model.md cost-model.md
cp ai/ai_pm/lab/artifacts/data-classification.md data-classification.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 24 --output-format json --tools "Read,Write" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
