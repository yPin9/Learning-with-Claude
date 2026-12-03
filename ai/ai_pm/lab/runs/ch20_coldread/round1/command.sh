#!/bin/sh
# 配方 P（BIBLE 第 4 節，含 2026-12-03 起的權限旗標）。在一個乾淨的工作目錄裡跑；
# 工作目錄裡只有下面複製進去的檔案（prompt.md 只經由 -p 傳入，不放進工作目錄）。
# 作者實跑的工作目錄：/tmp/lab/aipm/part04/work/ch20_coldread/round1
cp ai/ai_pm/lab/artifacts/prd-r1.md prd.md
cp ai/ai_pm/lab/artifacts/acceptance.md acceptance.md
cp ai/ai_pm/lab/artifacts/metrics.md metrics.md
cp ai/ai_pm/lab/artifacts/events.md events.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 12 --output-format json --tools Read --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
