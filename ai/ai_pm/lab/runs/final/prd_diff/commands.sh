#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
{ diff artifacts/practice-c/prd.md runs/final/prd/workdir_after/prd.txt || true; } > runs/final/prd_diff/diff.txt
{ diff runs/final/prd/workdir_after/prd.txt artifacts/final/prd.md || true; } > runs/final/prd_diff/diff_pm.txt
# 2026-12-03 補記：上面兩行原本寫成 `diff … || true > 檔`，重導只套到 true；凍結檔是當時另外擷取的 stdout，內容不受影響。已改成 { …; } > 檔。
