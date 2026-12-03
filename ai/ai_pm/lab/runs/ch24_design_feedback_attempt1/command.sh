#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part06/work/ch24_design_feedback
mkdir -p "$(dirname guidelines.md)" && cp ai/ai_pm/lab/runs/ch24_design_feedback_attempt1/guidelines.md guidelines.md
mkdir -p "$(dirname decision.md)" && cp ai/ai_pm/lab/runs/ch24_design_feedback_attempt1/decision.md decision.md
mkdir -p "$(dirname screenshots/01_loading.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/01_loading.png screenshots/01_loading.png
mkdir -p "$(dirname screenshots/02_proposal_P04.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/02_proposal_P04.png screenshots/02_proposal_P04.png
mkdir -p "$(dirname screenshots/03_confirmed.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/03_confirmed.png screenshots/03_confirmed.png
mkdir -p "$(dirname screenshots/04_edit_P04.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/04_edit_P04.png screenshots/04_edit_P04.png
mkdir -p "$(dirname screenshots/05_proposal_P04_equip_off_tz_off.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/05_proposal_P04_equip_off_tz_off.png screenshots/05_proposal_P04_equip_off_tz_off.png
mkdir -p "$(dirname screenshots/06_proposal_P03.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/06_proposal_P03.png screenshots/06_proposal_P03.png
mkdir -p "$(dirname screenshots/07_proposal_P03_notes_off.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/07_proposal_P03_notes_off.png screenshots/07_proposal_P03_notes_off.png
mkdir -p "$(dirname screenshots/08_proposal_P05.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/08_proposal_P05.png screenshots/08_proposal_P05.png
mkdir -p "$(dirname screenshots/09_clarify_P08.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/09_clarify_P08.png screenshots/09_clarify_P08.png
mkdir -p "$(dirname screenshots/10_decline_P09.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/10_decline_P09.png screenshots/10_decline_P09.png
mkdir -p "$(dirname screenshots/11_timeout.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/11_timeout.png screenshots/11_timeout.png
mkdir -p "$(dirname screenshots/12_backend_fail_K31.png)" && cp ai/ai_pm/lab/artifacts/prototype/screenshots/12_backend_fail_K31.png screenshots/12_backend_fail_K31.png
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 24 --output-format json --tools "Read" < /dev/null > output.json
