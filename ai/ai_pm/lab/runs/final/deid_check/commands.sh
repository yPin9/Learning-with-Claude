#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/deid.py --check data/feedback/deid/final_batch.csv > runs/final/deid_check/deid_check.txt
