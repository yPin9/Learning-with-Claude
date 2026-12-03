#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/trace.py evidence --case artifacts/final/case-study.md --index artifacts/final/evidence-index.md > runs/final/evidence/evidence.txt
uv run python scripts/final_chain.py > runs/final/evidence/final_chain.txt
shasum -a 256 artifacts/final/case-study.md artifacts/final/evidence-index.md > runs/final/evidence/sha.txt
