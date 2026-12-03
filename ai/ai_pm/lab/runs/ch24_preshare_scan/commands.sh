#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/preshare_scan.py artifacts/prototype/index.html artifacts/prototype/fixtures.json artifacts/prototype/README.md > runs/ch24_preshare_scan/scan.txt; echo exit=$? >> runs/ch24_preshare_scan/scan.txt
