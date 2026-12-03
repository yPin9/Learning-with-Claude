#!/bin/sh
# 確定性腳本的輸出（沒有模型呼叫）。在 ai/ai_pm/lab/ 底下執行。
uv run python scripts/trace.py chain > runs/ch16_chain/output.txt; echo "exit=$?" >> runs/ch16_chain/output.txt
uv run python scripts/trace.py chain --json > runs/ch16_chain/output.json
# 對照組：故意改錯五處的副本，應該 FAIL 5、exit 1
uv run python runs/ch16_chain/tamper_copy.py /tmp/chain_tamper
uv run python scripts/trace.py chain --artifacts /tmp/chain_tamper/artifacts > runs/ch16_chain/tamper.txt; echo "exit=$?" >> runs/ch16_chain/tamper.txt
