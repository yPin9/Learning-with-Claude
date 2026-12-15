#!/usr/bin/env bash
# Ch 3 的 agent 呼叫（2026-12-09 實際執行過一次，輸出凍結在本資料夾的 *.json）。
# 不要放進 lab/ch03/run.sh：agent 每次輸出不同、而且要花錢。要自己重跑，請在 /tmp 的空資料夾裡執行，
# 結果會和凍結的版本不同。
#   Claude Code 2.1.336，模型 claude-haiku-5-5，不給任何工具（--tools ""），只回文字。
set -euo pipefail
source /path/to/ai/agentic_verification/lab/env.sh     # 換成你的路徑
mkdir -p /tmp/av-scratch/ch03 && cd /tmp/av-scratch/ch03
cp "$AV_ROOT/lab/ch03/prompt.txt" "$AV_ROOT/lab/ch03/prompt-vague.txt" .
FLAGS=(-p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
       --output-format json --tools "" --model claude-haiku-5-5 --max-budget-usd 0.25)
for i in 1 2 3; do claude "${FLAGS[@]}" < prompt.txt > run-$i.json; done          # 規格寫清楚的版本
for i in 1 2 3; do claude "${FLAGS[@]}" < prompt-vague.txt > vague-$i.json; done  # 只有一句話的版本
