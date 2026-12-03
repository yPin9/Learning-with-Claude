#!/bin/sh
# 在 ai/ai_pm/lab 執行（確定性，沒有模型呼叫）。第一次先 npm ci（axe-core 4.14.1，見 package.json／package-lock.json）
npm ci
# 修改前：Ch 23 的 index.html 與 Ch 36 的 states.html
uv run python scripts/axe_scan.py artifacts/prototype/index.html artifacts/prototype/states.html --out runs/ch37_axe/before > runs/ch37_axe/output_before.txt
# 修改後：另存的 index-a11y.html、states-a11y.html（原檔不動）
uv run python scripts/axe_scan.py artifacts/prototype/index-a11y.html artifacts/prototype/states-a11y.html --out runs/ch37_axe/after > runs/ch37_axe/output_after.txt
diff -u artifacts/prototype/index.html artifacts/prototype/index-a11y.html > runs/ch37_axe/index-a11y.diff
diff -u artifacts/prototype/states.html artifacts/prototype/states-a11y.html > runs/ch37_axe/states-a11y.diff
# 修改後的版本原本的功能檢查仍要全過（截圖寫到暫存，不覆寫 LAB 裡的截圖）
uv run python artifacts/prototype/check_prototype.py --html artifacts/prototype/index-a11y.html --shots /tmp/aipm/ch37/shots_index > runs/ch37_axe/check_prototype_index-a11y.txt
uv run python artifacts/prototype/check_states.py --html artifacts/prototype/states-a11y.html --shots /tmp/aipm/ch37/shots_states > runs/ch37_axe/check_states_states-a11y.txt
