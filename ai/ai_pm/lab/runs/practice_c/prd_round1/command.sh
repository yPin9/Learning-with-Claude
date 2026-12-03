#!/bin/sh
# 配方 P（BIBLE 第 4 節，含權限旗標）；輸出用 stream-json --verbose 才看得到 Skill 工具呼叫。--tools 只開 Read,Write,Edit,Skill（不開 Bash）。
# 工作目錄裡只有下面複製進去的檔案；prompt.md 只經由 -p 傳入。作者實跑的工作目錄：/tmp/lab/aipm/practicec/work/prd_round1
L=ai/ai_pm/lab; R=$L/runs/practice_c/prd_round1
mkdir -p .claude/skills/pm-prd inputs
cp $L/skills/pm-prd/SKILL.md .claude/skills/pm-prd/SKILL.md
cp $L/artifacts/practice-a/one-pager.md $L/artifacts/practice-a/themes.md inputs/
for f in problem-statement options prioritization cost data-classification validation-plan; do cp $L/artifacts/practice-b/$f.md inputs/; done
cp $L/artifacts/practice-b/prioritization.csv $L/schema/scheduler.schema.json $L/prompts/scheduler_v0.md inputs/
cp $R/input-sch-rules.md inputs/sch-rules.md
cp $R/input-poc-report.txt inputs/poc-report.md        # 當次版本（LAB 版之後加了練習 C 補記）
cp $R/input-nlb-prd-example.txt inputs/nlb-prd-example.md          # = sed -n 1,232p $L/artifacts/prd.md
cp $R/input-scheduler-data-README.txt inputs/scheduler-data-README.md   # = data/scheduler/README.md 去掉「陷阱清單」
claude -p "$(cat $R/prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 40 --output-format stream-json --verbose --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.jsonl
