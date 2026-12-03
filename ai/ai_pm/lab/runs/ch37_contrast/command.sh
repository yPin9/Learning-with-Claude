#!/bin/sh
# 在 ai/ai_pm/lab 執行（確定性，沒有模型呼叫）
uv run python scripts/contrast.py artifacts/prototype/index.html artifacts/prototype/states.html > runs/ch37_contrast/output_before.txt
uv run python scripts/contrast.py artifacts/prototype/index-a11y.html artifacts/prototype/states-a11y.html > runs/ch37_contrast/output_after.txt
