#!/usr/bin/env bash
# Ch 16 的 agent 呼叫（2026-12-09 實際執行過，輸出凍結在本資料夾）。不要放進 lab/ch16/run.sh：
# agent 每次輸出不同、而且要花錢。要自己重跑，請在 repo 外的空資料夾執行，結果會和凍結的版本不同。
#   Claude Code 2.1.336；claude-haiku-5-5 每種 prompt 3 次、claude-opus-5-5 每種 prompt 2 次，共 10 次。
#   不給任何工具（--tools ""），只回文字；prompt 從中性副本（lab/tools/agent-copy.sh）組出來。
#   prompt-impl.txt = 五個模組的完整原始碼；prompt-spec.txt = 同樣五個模組，函式本體換成 `...`。
#   test_<prompt>_<模型>_<k>.py = 對應 JSON 的 result 欄位裡 ```python 區塊的原文，一字未改。
#   花費見 meta.tsv（合計 US$0.607）。
set -euo pipefail
source /path/to/ai/agentic_verification/lab/env.sh     # 換成你的路徑
mkdir -p /tmp/av-scratch/ch16 && cd /tmp/av-scratch/ch16
bash "$AV_ROOT/lab/tools/agent-copy.sh" /tmp/av-scratch/ch16/ws
python "$AV_ROOT/lab/ch16/build_prompts.py" /tmp/av-scratch/ch16/ws /tmp/av-scratch/ch16
call() {  # call <impl|spec> <model> <k> <budget>
  claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
    --output-format json --tools "" --model "$2" --max-budget-usd "$4" \
    < "prompt-$1.txt" > "$1-$(echo "$2" | sed 's/claude-//;s/-5-5//')-$3.json"
}
for k in 1 2 3; do for c in impl spec; do call "$c" claude-haiku-5-5 "$k" 0.3; done; done
for k in 1 2;   do for c in impl spec; do call "$c" claude-opus-5-5  "$k" 0.5; done; done
for f in *.json; do python - "$f" <<'PY'
import json, pathlib, re, sys
f = pathlib.Path(sys.argv[1])
code = re.findall(r"```python\n(.*?)```", json.load(open(f))["result"], re.S)[0]
pathlib.Path("test_" + f.stem.replace("-", "_") + ".py").write_text(code)
PY
done
