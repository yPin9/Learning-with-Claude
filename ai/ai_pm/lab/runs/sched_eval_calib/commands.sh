#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/sched_taxonomy.py --check > runs/sched_eval_calib/e01_taxonomy.txt
uv run python scripts/sched_split.py --check > runs/sched_eval_calib/e02_split.txt
uv run python scripts/merge_criteria.py --src labels/sched/author.jsonl --out labels/sched/author_judged.jsonl --map '{"SCR-J1": ["SCR-J1"], "SCR-J2": ["SCR-J2", "SCR-J3"], "SCR-J4": ["SCR-J4"]}' --split labels/sched/split.json --check > runs/sched_eval_calib/e03_merge_check.txt
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v1 > runs/sched_eval_calib/e04_grade_v1.txt
uv run python scripts/calibrate.py --labels labels/sched/author_judged.jsonl --judge runs/sched_judge_v1_on_dev --split labels/sched/split.json > runs/sched_eval_calib/e05_calib_judge_v1_dev.txt
uv run python scripts/calibrate.py --labels labels/sched/author_judged.jsonl --judge runs/sched_judge_v2_on_analysis --split labels/sched/split.json > runs/sched_eval_calib/e06_calib_judge_v2.txt
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v2_devcheck > runs/sched_eval_calib/e07_devcheck.txt
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v2_devcheck_fix > runs/sched_eval_calib/e08_devcheck_fix.txt
uv run python scripts/sched_testset_stats.py > runs/sched_eval_calib/e09_testset_stats.txt
uv run python scripts/grade_scheduler.py --requests data/requests/sched_testset_20.jsonl --validate-gold > runs/sched_eval_calib/e10_validate_testset.txt
uv run python scripts/sched_candidates.py --requests data/requests/sched_testset_20.jsonl --check > runs/sched_eval_calib/e11_context_check_testset.txt
uv run python scripts/cost.py runs/sched_analysis_v1 runs/sched_analysis_v2_devcheck --review-usd 0.5 > runs/sched_eval_calib/e12_cost_analysis.txt
