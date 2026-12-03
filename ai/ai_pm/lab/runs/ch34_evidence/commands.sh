#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/trace.py evidence > runs/ch34_evidence/evidence.txt
uv run python scripts/trace.py evidence --json > runs/ch34_evidence/evidence_json.txt
uv run python runs/ch34_evidence/tamper_check.py > runs/ch34_evidence/tamper.txt
shasum -a 256 artifacts/case-study.md artifacts/evidence-index.md scripts/trace.py scripts/trace_evidence.py runs/ch34_evidence/tamper_check.py > runs/ch34_evidence/sha256.txt
