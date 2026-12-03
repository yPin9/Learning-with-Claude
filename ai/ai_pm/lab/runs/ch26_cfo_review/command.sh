#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part06/work/ch26_cfo_review
mkdir -p "$(dirname proposal.md)" && cp ai/ai_pm/lab/runs/ch26_cfo_review/proposal_r0.txt proposal.md
mkdir -p "$(dirname proposal_numbers.json)" && cp ai/ai_pm/lab/runs/ch26_proposal_numbers_r0/proposal_numbers.json proposal_numbers.json
mkdir -p "$(dirname cost_model.json)" && cp ai/ai_pm/lab/artifacts/cost_model.json cost_model.json
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 8 --output-format json --tools "Read" < /dev/null > output.json
