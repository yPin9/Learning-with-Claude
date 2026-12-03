#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/trace.py cite artifacts/themes.md --csv data/feedback/deid/batch1.csv > runs/ch34_upstream/cite_themes.txt
uv run python scripts/trace.py cite artifacts/insights.md --csv data/feedback/deid/batch1.csv > runs/ch34_upstream/cite_insights.txt
uv run python scripts/trace.py chain > runs/ch34_upstream/chain.txt
uv run python scripts/trace.py metrics > runs/ch34_upstream/metrics.txt
