#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
/usr/bin/sqlite3 -header -column data/events.db < sql/funnel.sql > runs/ch38_queries/funnel.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/cohort_retention.sql > runs/ch38_queries/cohort_retention.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/dau_mau.sql > runs/ch38_queries/dau_mau.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/weekly_conversion_ci.sql > runs/ch38_queries/weekly_conversion_ci.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met12_booking_conversion.sql > runs/ch38_queries/met12_booking_conversion.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/met15_mobile_conversion.sql > runs/ch38_queries/met15_mobile_conversion.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/dq_duplicate_events.sql > runs/ch38_queries/dq_duplicate_events.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch38_event_vs_user_level.sql > runs/ch38_queries/ch38_event_vs_user_level.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch38_ratio_denominator.sql > runs/ch38_queries/ch38_ratio_denominator.txt
uv run python scripts/ci.py > runs/ch38_queries/ci.txt
uv run python scripts/ci.py --json > runs/ch38_queries/ci_json.txt
