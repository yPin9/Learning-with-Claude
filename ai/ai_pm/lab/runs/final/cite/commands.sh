#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/trace.py cite runs/final/synthesis/workdir_after/themes-draft.txt --csv data/feedback/deid/final_batch.csv > runs/final/cite/cite_draft.txt
uv run python scripts/trace.py cite artifacts/final/themes.md --csv data/feedback/deid/final_batch.csv > runs/final/cite/cite_final.txt
uv run python scripts/trace.py cite artifacts/final/comparison.md --csv data/feedback/deid/final_batch.csv > runs/final/cite/cite_comparison.txt
