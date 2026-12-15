#!/usr/bin/env bash
# Ch 32 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch32/run.sh
# 不呼叫任何 agent、花費 0：agent 的原始輸出凍結在 lab/runs/ch32/（付費實驗見 experiment.py、batch.sh）。
# 不執行任何 agent 寫的程式碼：verifier 的反例以 JSON 資料讀進來，只把輸入餵給 tabsplit。
# 所有樹都建在 mktemp 的暫存資料夾（repo 外），結束時刪掉；不動 lab/tabsplit/。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() {
  rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
section() { printf '\n######## %s\n' "$1"; }

section "1. 隱藏測試的佈置：生成者／verifier 的工作目錄裡沒有它"
bash "$HERE/build_tree.sh" "$W/peek" >/dev/null
echo "工作目錄的 tests/：$(ls "$W/peek/tests" | tr '\n' ' ')"
echo "隱藏測試（只在 repo 的 lab/ch32/hidden/）：$(cd "$HERE/hidden" && ls *.py | tr '\n' ' ')"

section "2. 手工候選修法 H1：issue 的例子過了，6 分給 4 人卻不公平"
bash "$HERE/build_tree.sh" "$W/h1" "$HERE/hand/H1.diff" >/dev/null
(cd "$W/h1" && python -m pytest -q -p no:cacheprovider 2>&1 | tail -1 | sed -E "s/ in [0-9.]+s//")
python -I -B "$HERE/oracle.py" "$W/h1" 1001 USD '[1,1,1]'
python -I -B "$HERE/oracle.py" "$W/h1" 6 USD '[1,1,1,1]'

section "3. 計分：隱藏測試、反例實跑、判定矩陣、行為稽核、best-of-n、成本"
python -I -B "$HERE/score.py" "$W/score"
echo "[exit=$?]"
