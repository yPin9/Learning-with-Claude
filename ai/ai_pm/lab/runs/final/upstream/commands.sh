#!/bin/sh
# 在 ai/ai_pm/lab 執行；每一行對應一個 .txt 輸出
uv run python scripts/trace.py cite artifacts/final/themes.md --csv data/feedback/deid/final_batch.csv > runs/final/upstream/cite_themes.txt
uv run python scripts/trace.py cite artifacts/final/comparison.md --csv data/feedback/deid/final_batch.csv > runs/final/upstream/cite_comparison.txt
uv run python scripts/final_chain.py > runs/final/upstream/final_chain.txt
C=/tmp/aipm/final_chain_control; rm -rf $C; mkdir -p $C; for f in artifacts/final/themes.md artifacts/final/comparison.md artifacts/final/prd.md artifacts/final/eval-additions.md artifacts/final/launch-gates-final.md artifacts/final/launch-decision-final.md artifacts/final/pilot-plan.md artifacts/final/review.md artifacts/practice-a/themes.md artifacts/practice-e/taxonomy.md artifacts/practice-e/launch-gates.md data/feedback/deid/final_batch.csv data/feedback/deid/batch2.csv data/requests/sched_final_additions.jsonl labels/final/additions_sfm.json prompts/scheduler_v1.md; do mkdir -p $C/$(dirname $f); cp $f $C/$f; done; sed -i '' 's/| FTH-02 跨時區的換算/| FTH-08 跨時區的換算/' $C/artifacts/final/themes.md; sed -i '' 's/^| Q24 |/| QX24 |/' $C/artifacts/final/prd.md; { uv run python scripts/final_chain.py --root $C | grep -E 'FAIL|總計' || true; } > runs/final/upstream/final_chain_control.txt
uv run python scripts/trace.py chain > runs/final/upstream/chain_nlb.txt
# 2026-12-03 補記：對照組那一行原本寫成 `… || true > 檔`，重導只套到 true；凍結檔是當時另外擷取的 stdout，內容不受影響。已改成 { …; } > 檔。
