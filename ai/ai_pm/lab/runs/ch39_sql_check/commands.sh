#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/sql_practice.py show q1 > runs/ch39_sql_check/q1_reference.txt
uv run python scripts/sql_practice.py show q1 --sql runs/ch39_claude_sql/q1/claude.sql > runs/ch39_sql_check/q1_claude.txt
uv run python scripts/sql_practice.py show q2 > runs/ch39_sql_check/q2_reference.txt
uv run python scripts/sql_practice.py show q2 --sql runs/ch39_claude_sql/q2/claude.sql > runs/ch39_sql_check/q2_claude.txt
uv run python scripts/sql_practice.py show q3 > runs/ch39_sql_check/q3_reference.txt
uv run python scripts/sql_practice.py show q3 --sql runs/ch39_claude_sql/q3/claude.sql > runs/ch39_sql_check/q3_claude.txt
uv run python scripts/sql_practice.py show q4 > runs/ch39_sql_check/q4_reference.txt
uv run python scripts/sql_practice.py show q4 --sql runs/ch39_claude_sql/q4/claude.sql > runs/ch39_sql_check/q4_claude.txt
uv run python scripts/sql_practice.py show q5 > runs/ch39_sql_check/q5_reference.txt
uv run python scripts/sql_practice.py show q5 --sql runs/ch39_claude_sql/q5/claude.sql > runs/ch39_sql_check/q5_claude.txt
uv run python scripts/sql_practice.py show q6 > runs/ch39_sql_check/q6_reference.txt
uv run python scripts/sql_practice.py show q6 --sql runs/ch39_claude_sql/q6/claude.sql > runs/ch39_sql_check/q6_claude.txt
uv run python scripts/sql_practice.py show q7 > runs/ch39_sql_check/q7_reference.txt
uv run python scripts/sql_practice.py show q7 --sql runs/ch39_claude_sql/q7/claude.sql > runs/ch39_sql_check/q7_claude.txt
uv run python scripts/sql_practice.py show q8 > runs/ch39_sql_check/q8_reference.txt
uv run python scripts/sql_practice.py show q8 --sql runs/ch39_claude_sql/q8/claude.sql > runs/ch39_sql_check/q8_claude.txt
uv run python scripts/sql_practice.py show q9 > runs/ch39_sql_check/q9_reference.txt
uv run python scripts/sql_practice.py show q9 --sql runs/ch39_claude_sql/q9/claude.sql > runs/ch39_sql_check/q9_claude.txt
uv run python scripts/sql_practice.py show q10 > runs/ch39_sql_check/q10_reference.txt
uv run python scripts/sql_practice.py show q10 --sql runs/ch39_claude_sql/q10/claude.sql > runs/ch39_sql_check/q10_claude.txt
uv run python scripts/sql_practice.py show q4 --sql sql/ch39_q4_trace.sql --sample-only > runs/ch39_sql_check/q4_trace.txt
uv run python scripts/sql_practice.py show q10 --sql sql/ch39_counterexamples/q10_bookings_table.sql > runs/ch39_sql_check/counterexample_q10_bookings_table.txt
uv run python scripts/sql_practice.py show q1 --sql sql/ch39_counterexamples/q1_between_and_rowcount.sql > runs/ch39_sql_check/counterexample_q1_between_and_rowcount.txt
uv run python scripts/sql_practice.py show q2 --sql sql/ch39_counterexamples/q2_julianday_and_denominator.sql > runs/ch39_sql_check/counterexample_q2_julianday_and_denominator.txt
uv run python scripts/sql_practice.py show q3 --sql sql/ch39_counterexamples/q3a_string_compare.sql > runs/ch39_sql_check/counterexample_q3a_string_compare.txt
uv run python scripts/sql_practice.py show q3 --sql sql/ch39_counterexamples/q3b_any_event.sql > runs/ch39_sql_check/counterexample_q3b_any_event.txt
uv run python scripts/sql_practice.py show q3 --sql sql/ch39_counterexamples/q3c_both_errors_cancel_out.sql > runs/ch39_sql_check/counterexample_q3c_both_errors_cancel_out.txt
uv run python scripts/sql_practice.py show q4 --sql sql/ch39_counterexamples/q4_room_only_join_rank.sql > runs/ch39_sql_check/counterexample_q4_room_only_join_rank.txt
uv run python scripts/sql_practice.py show q5 --sql sql/ch39_counterexamples/q5_baseline_all_tenants.sql > runs/ch39_sql_check/counterexample_q5_baseline_all_tenants.txt
uv run python scripts/sql_practice.py show q6 --sql sql/ch39_counterexamples/q6_fixed_offsets_no_dst.sql > runs/ch39_sql_check/counterexample_q6_fixed_offsets_no_dst.txt
uv run python scripts/sql_practice.py show q7 --sql sql/ch39_counterexamples/q7_julianday_cast_last_booking.sql > runs/ch39_sql_check/counterexample_q7_julianday_cast_last_booking.txt
uv run python scripts/sql_practice.py show q8 --sql sql/ch39_counterexamples/q8_offices_all_elements_join_count.sql > runs/ch39_sql_check/counterexample_q8_offices_all_elements_join_count.txt
uv run python scripts/sql_practice.py show q9 --sql sql/ch39_counterexamples/q9_rows_window_any_event.sql > runs/ch39_sql_check/counterexample_q9_rows_window_any_event.txt
/usr/bin/sqlite3 -header -column data/events.db < sql/ch39_q7_julianday_drift.sql > runs/ch39_sql_check/q7_julianday_drift.txt
uv run python scripts/sql_practice.py show q8 --sql sql/ch39_q8_before_review.sql > runs/ch39_sql_check/q8_before_review.txt
uv run python scripts/sql_practice.py check > runs/ch39_sql_check/check.txt
uv run python scripts/sql_practice.py check --json > runs/ch39_sql_check/check_json.txt
uv run python scripts/sql_practice.py counter > runs/ch39_sql_check/counter.txt
uv run python scripts/sql_practice.py tzcheck > runs/ch39_sql_check/tzcheck.txt
