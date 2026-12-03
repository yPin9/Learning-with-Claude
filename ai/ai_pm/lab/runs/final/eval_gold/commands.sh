#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/grade_scheduler.py --requests data/requests/sched_final_additions.jsonl --validate-gold --slots > runs/final/eval_gold/validate_gold.txt
uv run python scripts/sched_candidates.py --requests data/requests/sched_final_additions.jsonl --check > runs/final/eval_gold/candidates_check.txt
uv run python scripts/sched_testset_stats.py --testset data/requests/sched_final_additions.jsonl --sfm labels/final/additions_sfm.json > runs/final/eval_gold/stats_vs_analysis.txt
uv run python scripts/sched_testset_stats.py --testset data/requests/sched_final_additions.jsonl --sfm labels/final/additions_sfm.json --analysis data/requests/sched_testset_20.jsonl > runs/final/eval_gold/stats_vs_testset.txt
