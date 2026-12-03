#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
/usr/bin/sqlite3 -header -column data/events.db < sql/pilot_did.sql > runs/ch27_pilot_queries/pilot_did.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/pilot_weekly.sql > runs/ch27_pilot_queries/pilot_weekly.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/pilot_nl_breakdown.sql > runs/ch27_pilot_queries/pilot_nl_breakdown.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/monitor_daily.sql > runs/ch27_pilot_queries/monitor_daily.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/pilot_stop_rules.sql > runs/ch27_pilot_queries/pilot_stop_rules.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ghost_by_lead_time.sql > runs/ch27_pilot_queries/ghost_by_lead_time.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch39_q10_pilot_ghost_by_via.sql > runs/ch27_pilot_queries/ch39_q10_pilot_ghost_by_via.txt
uv run python scripts/pilot_sample_size.py > runs/ch27_pilot_queries/sample_size.txt
