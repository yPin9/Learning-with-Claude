#!/bin/sh
# 配方 P（BIBLE 第 4 節，含權限旗標）；輸出改用 stream-json --verbose 以便看到 Skill 工具呼叫。
# 工作目錄裡只有下面複製進去的檔案；prompt.md 只經由 -p 傳入。
# 作者實跑的工作目錄：/tmp/lab/aipm/part05/work/ch21_without_skill
cp ai/ai_pm/lab/data/feedback/deid/batch1.csv batch1.csv
mkdir -p scripts
cp ai/ai_pm/lab/scripts/trace.py scripts/trace.py
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 20 --output-format stream-json --verbose --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
