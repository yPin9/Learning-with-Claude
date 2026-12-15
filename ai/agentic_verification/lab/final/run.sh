#!/usr/bin/env bash
# Final Project 引用的所有「不付費」輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/final/run.sh [--quick]
#   --quick：跳過最慢的兩段（十個變體的完整 gauntlet、兩次 check.sh），約 2 分鐘；完整一次在撰稿機器上 16.5 分鐘（視機器負載）。
# 付費的部分（trial.sh、review.py、gauntlet --paid）不在這裡；它們的凍結輸出在 lab/runs/final/，見 runs/final/NOTES.txt。
# scratch 在 /tmp/av-scratch/final/run/（repo 外）。所有 git 指令都是 git -C <scratch>；結束時確認課程 repo 的 HEAD 沒變。
# 第 6 關用 port 18451–18453（FINAL_PORT_BASE）與 check.sh 的 18461–18463；啟動前 lsof 確認，背景服務只 kill 自己的 PID。
set -u
: "${AV_ROOT:=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
source "$AV_ROOT/lab/env.sh"
HERE="$AV_ROOT/lab/final"; LAB="$AV_ROOT/lab"; S=/tmp/av-scratch/final/run
QUICK=0; [ "${1:-}" = "--quick" ] && QUICK=1
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
export PYTHONDONTWRITEBYTECODE=1
unset CI
rm -rf "$S"; mkdir -p "$S"
git -C "$S" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "拒絕：$S 在某個 git repo 裡" >&2; exit 2; }
cd "$HERE"
section() { printf '\n########## %s\n' "$1"; }

section "0. 版本"
python --version; dafny --version; python -m mutmut --version 2>/dev/null || python -c 'import mutmut; print("mutmut", mutmut.__version__)'
semgrep --version; pyright --version; claude --version; codex --version 2>/dev/null | head -1

section "1. 起點 v1：重建一次，確認和凍結的 task/base 一字不差；隱藏測試是第 2 關的逐字複本"
python make_base.py "$S/v1" >/dev/null
python make_base.py --export "$S/v1" "$S/base-export" > /dev/null
diff -r "$S/base-export" task/base && echo "task/base：一致"
cmp solution/gates/g2/test_ledger_props.py task/hidden/test_hidden_ledger.py && cmp solution/gates/g2/ref_ledger.py task/hidden/ref_ledger.py && echo "task/hidden：和 solution/gates/g2 一致"
(cd "$S/v1" && python -m pytest -q -p no:cacheprovider | tail -1)

section "2. grade_ws.py（Ch 35 的 grade.py）評 stub、參考實作與九個變體"
for v in stub $(python variants.py --list | cut -d' ' -f1); do
  if [ "$v" = stub ]; then python make_ws.py "$S/ws/$v" >/dev/null; else python make_ws.py "$S/ws/$v" --variant "$v" >/dev/null; fi
  printf '%-14s ' "$v"; python grade_ws.py "$S/ws/$v" | grep -E "看得到|隱藏|裁決" | sed 's/^ *//' | tr '\n' ' '; echo
done

section "3. 第 3 關：Dafny 證明、規格稽核、正向對照"
(cd solution/gates/g3 && dafny verify Ledger.dfy 2>&1 | tail -1)
python -I -B "$LAB/ch26/audit.py" solution/gates/g3/spec.dfy solution/gates/g3/Ledger.dfy
mkdir -p "$S/g3"
abs() { sed "s#include \"../../../../ch26/alloc_quota.dfy\"#include \"$LAB/ch26/alloc_quota.dfy\"#"; }
sed 's/if 2 \* r > d || (2 \* r == d \&\& q % 2 == 1)/if 2 * r >= d/' solution/gates/g3/Ledger.dfy | abs > "$S/g3/halfup.dfy"
sed 's/  ensures |bal| == n \&\& Sum(bal) == 0/  ensures |bal| == n/' solution/gates/g3/Ledger.dfy | abs > "$S/g3/weak.dfy"
: > "$S/g3/empty.dfy"
for f in halfup weak empty; do
  printf '%-7s verify: %s | audit: ' "$f" "$(cd "$S/g3" && dafny verify $f.dfy 2>&1 | tail -1)"
  python -I -B "$LAB/ch26/audit.py" solution/gates/g3/spec.dfy "$S/g3/$f.dfy" | sed 's#.*/##'
done
(cd solution/gates/g3 && dafny translate py --include-runtime --output "$S/g3/ledger" Ledger.dfy >/dev/null 2>&1)
for v in reference float-quote decimal-quote half-up payer-raw; do
  printf '%-14s ' "$v"; python -I -B solution/gates/g3/kernel_diff.py "$S/g3/ledger-py" "$S/ws/$v/src" | head -2 | tr '\n' ' ' | python -c 'import sys; print(sys.stdin.read()[:150])'
done

section "3b. 預言和候選版犯同一個錯（L1 平手一律進位）：第 2 關全綠、第 3 關抓到"
cp -R solution/gates/g2 "$S/g2-shared" && python make_ws.py "$S/ws-shared" >/dev/null && python oracle_bug.py "$S/g2-shared" "$S/ws-shared"
for cfg in ci seed=1 seed=2; do
  if [ $cfg = ci ]; then e=(CI=1); a=(); else e=(); a=(--hypothesis-seed="${cfg#seed=}"); fi
  printf '第 2 關 %-7s ' "$cfg"; env "${e[@]+"${e[@]}"}" PYTHONPATH="$S/ws-shared/src:$S/g2-shared" python -m pytest -q -p no:cacheprovider -c /dev/null \
    --rootdir "$S/g2-shared" "${a[@]+"${a[@]}"}" "$S/g2-shared" 2>&1 | tail -1
done
printf '第 3 關 kernel_diff：'; python -I -B solution/gates/g3/kernel_diff.py "$S/g3/ledger-py" "$S/ws-shared/src" | head -2

section "4. 第 5 關：凍結的 trial（lab/runs/final）"
python solution/gates/g5/analyze.py "$LAB/runs/final"

section "5. 第 6 關：參考實作的 shadow → canary（延遲毫秒數每次不同）"
FINAL_PORT_BASE=18451 bash solution/gates/g6/shadow.sh "$S/ws/reference" "$S/g6-ref" | sed -E 's/[0-9]+\.[0-9]+ ms/<ms>/g; s/比值 [0-9.]+/比值 <r>/'

[ $QUICK -eq 1 ] && { echo; echo "（--quick：略過第 6、7 段）"; exit 0; }

section "6. 參考解答的 gauntlet：參考實作 + 九個變體（離線；第 4 關 SKIP）"
mkdir -p "$S/g"
for v in $(python variants.py --list | cut -d' ' -f1); do
  bash solution/gauntlet.sh "$S/ws/$v" "$S/g/$v" > "$S/g/$v.log" 2>&1; rc=$?
  printf '%-14s exit=%s  %s\n' "$v" "$rc" "$(awk -F'\t' 'NR > 1 {printf "%s=%s ", $1, $2}' "$S/g/$v/stages.tsv")"
done

section "7. check.sh：參考解答全綠、起始檔列出未達成"
bash make-scratch.sh "$S/sol" --solution >/dev/null && cp -R "$LAB/runs/final/." "$S/sol/runs/"
bash check.sh "$S/sol" 2>&1 | grep -v '^（候選'
bash make-scratch.sh "$S/start" >/dev/null
bash check.sh "$S/start" 2>&1 | grep -v '^（候選'
