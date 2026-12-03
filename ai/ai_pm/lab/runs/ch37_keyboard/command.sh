#!/bin/sh
# 在 ai/ai_pm/lab 執行（確定性，沒有模型呼叫）
uv run python scripts/keyboard_walk.py artifacts/prototype/index.html artifacts/prototype/states.html --json runs/ch37_keyboard/before.json > runs/ch37_keyboard/output_before.txt
uv run python scripts/keyboard_walk.py artifacts/prototype/index-a11y.html artifacts/prototype/states-a11y.html --json runs/ch37_keyboard/after.json > runs/ch37_keyboard/output_after.txt
