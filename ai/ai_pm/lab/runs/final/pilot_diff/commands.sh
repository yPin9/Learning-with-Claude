#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
diff artifacts/practice-d/pilot-plan.md runs/final/pilot/workdir_after/pilot-plan.txt || true > runs/final/pilot_diff/diff.txt
diff runs/final/pilot/workdir_after/pilot-plan.txt artifacts/final/pilot-plan.md || true > runs/final/pilot_diff/diff_pm.txt
