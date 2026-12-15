#!/usr/bin/env bash
# Ch 2 的 agent 呼叫（2026-12-09T14:13:49Z 實際執行過一次，輸出凍結在本資料夾的 run-1.json）。
# 不要放進 lab/ch02/run.sh：agent 每次輸出不同、而且要花錢。要自己重跑，請在 /tmp 的空資料夾裡執行，
# 結果會和凍結的版本不同。
#   Claude Code 2.1.336，模型 claude-haiku-5-5，不給任何工具（--tools ""），只回文字。
#   prompt.txt = tabsplit 的 allocate.py 與 money.py 原文 + 最後一段英文指示（「must all pass」）。
#   test_haiku.py = run-1.json 的 result 欄位裡 ```python 區塊的原文，一字未改。
set -euo pipefail
source /path/to/ai/agentic_verification/lab/env.sh     # 換成你的路徑
mkdir -p /tmp/av-scratch/ch02 && cd /tmp/av-scratch/ch02
cp "$AV_ROOT/lab/runs/ch02/prompt.txt" .
claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format json --tools "" --model claude-haiku-5-5 --max-budget-usd 0.5 < prompt.txt > run-1.json
python - <<'PY'
import json, pathlib, re
code = re.search(r"```python\n(.*?)```", json.load(open("run-1.json"))["result"], re.S).group(1)
pathlib.Path("test_haiku.py").write_text(code)
PY
