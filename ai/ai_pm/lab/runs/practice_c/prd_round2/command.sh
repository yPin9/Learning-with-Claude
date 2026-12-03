#!/bin/sh
# 配方 P，和 prd_round1 相同的旗標。工作目錄＝prd_round1 的工作目錄（.claude/、inputs/）＋上一輪草稿＋審查意見。
L=ai/ai_pm/lab; R1=$L/runs/practice_c/prd_round1; R=$L/runs/practice_c/prd_round2
# 先照 $R1/command.sh 準備 .claude/skills/pm-prd 與 inputs/（不執行最後一行 claude）
cp $R1/input-poc-report.txt inputs/poc-report.md   # 當次版本（LAB 版之後加了練習 C 補記）
cp $R1/draft.txt prd-draft.md
cp $R/input-review-round1.md review-round1.md
claude -p "$(cat $R/prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 40 --output-format stream-json --verbose --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
