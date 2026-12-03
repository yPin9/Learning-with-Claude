#!/bin/sh
# 在 ai/ai_pm/lab 執行（確定性，沒有模型呼叫）
uv run python artifacts/prototype/check_prototype.py > runs/ch23_playwright/output.txt
uv run python artifacts/prototype/check_prototype.py --html runs/ch23_prototype/workdir_after/index.html --shots /tmp/lab/aipm/part06/shots_raw > runs/ch23_playwright/output_claude_draft.txt
