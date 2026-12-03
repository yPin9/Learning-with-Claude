#!/bin/sh
# 在 ai/ai_pm/lab 執行（確定性，沒有模型呼叫）
uv run python artifacts/prototype/check_states.py > runs/ch36_states/output.txt
