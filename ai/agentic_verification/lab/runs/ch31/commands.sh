#!/usr/bin/env bash
# Ch 31 的付費 judge 呼叫（2026-12-10 實際執行過，輸出凍結在本資料夾）。不要放進 lab/ch31/run.sh：
# 模型每次輸出不同，而且要花錢。要自己重跑，請在 repo 外執行，結果會和凍結的版本不同。
#   Claude Code 2.1.336；judge 一律 --tools ""（沒有任何工具，只回文字），工作目錄 /tmp/av-scratch/ch31/cwd。
#   每次呼叫：claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
#             --output-format json --tools "" --model <M> --max-budget-usd 0.10   （prompt 從 stdin）
#   prompt 由 lab/ch31/build_prompt.py 組成；每個資料夾的 meta.tsv 記 prompt 的 sha256、指定模型、
#   實際回覆的模型（JSON 的 modelUsage 鍵）、花費。run.sh 第 4 節會重組 prompt 核對 sha256。
#   opus 的呼叫裡，modelUsage 另外出現一筆 claude-haiku-5-5（每次約 US$0.0006）：是 Claude Code 自己的附帶呼叫，
#   判決文字來自 opus；JSON 沒有記錄那筆 haiku 呼叫的用途。
#   rubric（lab/ch31/rubrics/）與 gold_v1 在第一次付費呼叫（pilot）之前寫好；gold_v2 與 c17–c19 是看過結果之後才加的。
#   合計 352 次、US$1.1818（逐項見 run.sh 第 6 節最後一段）。
set -euo pipefail
source /path/to/ai/agentic_verification/lab/env.sh     # 換成你的路徑
mkdir -p /tmp/av-scratch/ch31 && cd /tmp/av-scratch/ch31
bash "$AV_ROOT/lab/tools/agent-copy.sh" /tmp/av-scratch/ch31/base
python "$AV_ROOT/lab/ch31/make_cases.py" base cases          # 會和 lab/ch31/cases/ 相同
R() { python "$AV_ROOT/lab/ch31/run_judge.py" base cases /tmp/av-scratch/ch31/runs "$@"; }
R pilot                                  # 2 次，量單次花費（haiku 約 US$0.002）
R binary --k 5 --cap 0.4 --jobs 6        # 16 case × 5
R long   --k 5 --cap 0.15 --jobs 6       # 4 個 FAIL case 換長版 PR 說明 × 5
R score  --k 3 --cap 0.25 --jobs 6       # 16 case × 3，1–10 分
R pairwise --k 3 --cap 0.3 --jobs 6      # 7 對 × 兩種順序 × 3
R round2 --k 5 --cap 0.3 --jobs 6        # 第二輪：c17–c19 × 5，5 對 × 兩種順序 × 5
R testreview --k 3 --cap 0.1 --jobs 6    # 審兩個原本的測試檔 × 3
# 第三輪（看過前兩輪才加；rubric 在跑之前寫好）：
R score2 --k 3 --cap 0.15 --jobs 6       # 1–10 分，但判準、範圍、反例欄和 binary 相同
R audit  --k 3 --cap 0.15 --jobs 6       # 沒有 issue：直接審六個模組（「在 tabsplit 上」）
O() { python "$AV_ROOT/lab/ch31/run_judge.py" base cases /tmp/av-scratch/ch31/runs-opus "$@" --model claude-opus-5-5; }
O pilot --cap 0.2                        # 存成 opus-pilot/
O binary --k 1 --cap 0.65 --jobs 6       # 存成 opus-binary/
O ambig  --k 1 --cap 0.2 --jobs 4        # 存成 opus-ambig/
# opus-attrib/：一次 --output-format stream-json --verbose 的 opus 呼叫，確認判決文字來自 opus（見該資料夾 README.txt）
# 之後：把 runs/* 與 runs-opus/*（改名加 opus- 前綴）複製到 lab/runs/ch31/，再跑 lab/tools/scrub-runs.py 與 --check。
