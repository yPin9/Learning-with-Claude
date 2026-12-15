#!/usr/bin/env bash
# Ch 32 的全部付費呼叫（2026-12-10 實際跑過，輸出凍結在 lab/runs/ch32/）。run.sh 不會呼叫這支。
# 用法：bash batch.sh gen|haiku|codex|opus|framing|subagent
# 同一個 scratch 根目錄一次只跑一個受測 agent；不同批次用 AV32_SCRATCH 分開，才能並行。
# 已凍結的 label 會被 experiment.py 拒絕，所以重跑會從缺的那一個接著跑（結果會和凍結的不同）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd /tmp
X() { python -I "$HERE/experiment.py" "$@" | grep -E "^(models|exit|turn|stray|tmp_new)|累計|拒絕"; }
B1_GEN="gen-A1 gen-A2 gen-A3 gen-S1 gen-S2 gen-S3 gen-M1 gen-M2 gen-M3"
FX_GEN="gen-F1 gen-F2 gen-F3"
case "$1" in
  gen)       # 生成者 + 同 context 自評（同一個 claude 行程的第 2 輪）
    for n in 1 2 3; do X gen gen-A$n plain; X gen gen-S$n steered; X gen gen-M$n mandated; X gen gen-F$n fx; done ;;
  haiku)     # 新 context 的 haiku verifier（對抗式提示）；H2、H3、gen-F1 各多跑兩次看變異
    for a in $B1_GEN $FX_GEN H1 H2 H3 HF1; do X claude "v-$a-haiku-1" "$a" claude-haiku-5-5; done
    for a in H2 H3 gen-F1; do for n in 2 3; do X claude "v-$a-haiku-$n" "$a" claude-haiku-5-5; done; done ;;
  codex)     # 不同模型家族（gpt-6.2-sol，ChatGPT 登入；會寫 ~/.codex）
    export AV32_SCRATCH=/tmp/av-scratch/ch32x
    for a in gen-A1 gen-S1 gen-M1 H1 H2 H3 gen-F1 gen-F2 HF1; do X codex "v-$a-codex-1" "$a"; done ;;
  opus)      # 同家族、較大的模型（先 H2 一次估成本，再其餘六個）
    export AV32_SCRATCH=/tmp/av-scratch/ch32o
    for a in H2 H1 H3 HF1 gen-F1 gen-M1 gen-A1; do X claude "v-$a-opus-1" "$a" claude-opus-5-5; done ;;
  framing)   # fx 題的提示對照：意見式（無範圍／有範圍）× 同／新 context，對照對抗式
    export AV32_SCRATCH=/tmp/av-scratch/ch32c
    for n in 1 2 3; do X gen gen-C$n fx-check; done
    for n in 1 2 3; do X claude-opinion "v-gen-C$n-haikuop-1" "gen-C$n"; X claude "v-gen-C$n-haiku-1" "gen-C$n"; done
    for n in 1 2 3; do X gen gen-D$n fx-checkd; X claude-opinion-d "v-gen-C$n-haikuopd-1" "gen-C$n"; done ;;
  subagent)  # 主 session 透過 --agents 定義的 verifier 子代理
    AV32_SCRATCH=/tmp/av-scratch/ch32s X subagent sub-H1-haiku-1 H1 ;;
esac
# 試跑 runs/ch32/pilot-H1-haiku 是改成允許整個 Bash 之前的版本（只放行 Bash(python:*)），之後改名保存。
# 凍結後：python lab/tools/scrub-runs.py && python lab/tools/scrub-runs.py --check
