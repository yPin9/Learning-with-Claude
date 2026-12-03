#!/bin/sh
# 配方 P（含權限旗標）；用 pm-prototype skill，輸出用 stream-json --verbose 才看得到 Skill 工具呼叫。
# --tools 只開 Read,Write,Edit,Skill（不開 Bash：Ch 23 的原型呼叫有 7 次 Bash 被權限擋下，這次在 prompt 裡直接說明不能執行指令）。
# 工作目錄裡只有下面複製進去的檔案；prompt.md 只經由 -p 傳入、不在工作目錄裡。作者實跑的工作目錄：/tmp/lab/aipm/practiced/work/prototype
L=ai/ai_pm/lab; R=$L/runs/practice_d/prototype
mkdir -p .claude/skills/pm-prototype inputs
cp $L/skills/pm-prototype/SKILL.md .claude/skills/pm-prototype/SKILL.md
uv run --project $L python $L/scripts/sched_prototype_fixtures.py --check   # fixtures.json 和凍結輸出一致
cp $L/artifacts/practice-d/prototype/fixtures.json inputs/fixtures.json
cp $R/input-README.md inputs/README.md                       # PM 寫的「這個原型要幫我們決定什麼」
cp $R/input-prd-sections-1-8.txt inputs/prd-sections-1-8.md  # = artifacts/practice-c/prd.md 第 1–8 節（awk '/^## 9\. /{exit} {print}'）
claude -p "$(cat $R/prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 40 --output-format stream-json --verbose --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
