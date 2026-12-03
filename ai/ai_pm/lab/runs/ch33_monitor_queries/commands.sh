#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
/usr/bin/sqlite3 -header -column data/events.db < sql/ch33_monitor_daily.sql > runs/ch33_monitor_queries/ch33_monitor_daily.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch33_monitor_weekly.sql > runs/ch33_monitor_queries/ch33_monitor_weekly.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch33_version_drift.sql > runs/ch33_monitor_queries/ch33_version_drift.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch33_review_sample.sql > runs/ch33_monitor_queries/ch33_review_sample.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/monitor_daily.sql > runs/ch33_monitor_queries/monitor_daily.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met01_nl_2min_completion.sql > runs/ch33_monitor_queries/met01_nl_2min_completion.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met03_first_proposal_acceptance.sql > runs/ch33_monitor_queries/met03_first_proposal_acceptance.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met04_proposal_edit_rate.sql > runs/ch33_monitor_queries/met04_proposal_edit_rate.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met05_post_clarify_completion.sql > runs/ch33_monitor_queries/met05_post_clarify_completion.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met06_thumbs_down_rate.sql > runs/ch33_monitor_queries/met06_thumbs_down_rate.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met07_decline_fallback_completion.sql > runs/ch33_monitor_queries/met07_decline_fallback_completion.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met08_cost_per_success.sql > runs/ch33_monitor_queries/met08_cost_per_success.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met09_p95_latency.sql > runs/ch33_monitor_queries/met09_p95_latency.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met10_ghost_rate.sql > runs/ch33_monitor_queries/met10_ghost_rate.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met11_rebook_rate.sql > runs/ch33_monitor_queries/met11_rebook_rate.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/pilot_nl_breakdown.sql > runs/ch33_monitor_queries/pilot_nl_breakdown.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/pilot_weekly.sql > runs/ch33_monitor_queries/pilot_weekly.txt
uv run python scripts/monitor_sample_size.py > runs/ch33_monitor_queries/sample_size.txt
