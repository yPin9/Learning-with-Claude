#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/final_gate_check.py > runs/final/eval_decision/f00_gate_check.txt
uv run python scripts/cost.py runs/final/sched_additions_v2 runs/sched_testset_v2 --review-usd 0.5 > runs/final/eval_decision/f01_cost.txt
uv run python scripts/grade_scheduler.py --requests data/requests/sched_final_additions.jsonl --run runs/final/sched_additions_v2 --length-check --check-query > runs/final/eval_decision/f02_grade.txt
uv run python scripts/final_gate_check.py --stat > runs/final/eval_decision/f03_stat.txt
