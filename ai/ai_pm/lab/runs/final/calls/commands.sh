#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/final_gate_check.py --calls > runs/final/calls/calls.txt
