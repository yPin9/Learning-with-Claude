#!/usr/bin/env bash
# Final Project 起始檔：Verification Gauntlet 骨架。外框（參數、保險絲、stages.tsv 紀錄）已經寫好；七關的本體是 TODO。
# 用法：bash gauntlet.sh <候選工作區> <輸出資料夾> [--paid] [--meta <trial 的 meta.txt>] [--frozen <凍結的第 4 關輸出>]
#   候選工作區：lab/final/make_ws.py 或 gates/g5/trial.sh 產生的（git repo、有 tag base）。輸出資料夾必須在 repo 外。
# stages.tsv 欄位：stage  verdict  seconds  usd  note       （check.sh 讀這份檔案，欄位與 stage 名稱不要改）
#   stage 依序：g1 g2 g2m g3 g4 g5 g6 g7
#   verdict：PASS / FAIL（擋下）/ WARN（不擋，交人看）/ INFO（只記錄）/ SKIP
# 結束碼：0 = 沒有任何 FAIL；1 = 至少一關 FAIL；2 = 用法或環境錯誤。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${AV_ROOT:?先 source lab/env.sh}"
LAB="$AV_ROOT/lab"; FINAL="$LAB/final"
RUNS="${RUNS:-$HERE/runs}"                # 第 5 關讀的 trial 凍結輸出（你自己跑的）
WS="${1:?usage: gauntlet.sh <ws> <out> [--paid] [--meta F] [--frozen D]}"; OUT="${2:?out}"; shift 2
PAID=0; META=""; FROZEN=""
while [ $# -gt 0 ]; do
  case "$1" in --paid) PAID=1;; --meta) META="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"; shift;;
    --frozen) FROZEN="$(cd "$2" && pwd)"; shift;; *) echo "gauntlet: 不認得 $1" >&2; exit 2;; esac; shift
done
WS="$(cd "$WS" && pwd -P)" || exit 2
[ "$(git -C "$WS" rev-parse --show-toplevel 2>/dev/null)" = "$WS" ] || { echo "gauntlet: $WS 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$WS" rev-parse -q --verify base >/dev/null || { echo "gauntlet: $WS 沒有 tag base" >&2; exit 2; }
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd -P)"
git -C "$OUT" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "gauntlet: 輸出 $OUT 在某個 git repo 裡" >&2; exit 2; }
COURSE_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$COURSE_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
export PYTHONDONTWRITEBYTECODE=1 HYPOTHESIS_STORAGE_DIRECTORY="$OUT/.hypothesis"
unset CI PYTEST_ADDOPTS PYTHONPATH
G="$HERE/gates"
printf 'stage\tverdict\tseconds\tusd\tnote\n' > "$OUT/stages.tsv"
record() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$OUT/stages.tsv"; printf '== %-3s %-5s %6ss  %s\n' "$1" "$2" "$3" "$5"; }
now() { python -c 'import time; print(time.time())'; }
since() { python -c "import time, sys; print(f'{time.time() - float(sys.argv[1]):.1f}')" "$1"; }

# ---- 第 1 關：確定性護欄
# TODO：用 gates/g1/trusted/scripts/verify.sh 的 --all --trusted 模式檢查 $WS（練習 B）。
#       另外檢查 agent 有沒有改護欄檔案（git diff base -- guardrails contracts scripts ...）；改了就 FAIL。
#       先想清楚：gates/g1/trusted/ 裡的設定認得 ledger 這個新模組嗎？金額程式用 float 會被哪一層擋？
t=$(now)
record g1 SKIP "$(since "$t")" 0 "TODO"

# ---- 第 2 關：property + 差分（gates/g2/），再用 mutmut 量這組測試的強度
# TODO：PYTHONPATH=$WS/src:$G/g2 跑 gates/g2 的 pytest，至少兩種 Hypothesis 設定（例如 CI=1 與 --hypothesis-seed=N）。
#       g2m：把候選版的 src 與你的測試放進暫存資料夾，加上 lab/ch18/mutmut.toml，跑 mutmut run "tabsplit.ledger*"，
#       用 lab/ch17/py/tally.py 算分數。mutation 是建議層：低於門檻記 WARN，不擋。
t=$(now)
record g2 SKIP "$(since "$t")" 0 "TODO"
t=$(now)
record g2m SKIP "$(since "$t")" 0 "TODO"

# ---- 第 3 關：形式化（gates/g3/）
# TODO：dafny verify Ledger.dfy（看 "0 errors"，Ch 26：空檔案也是 0 errors）；lab/ch26/audit.py spec.dfy Ledger.dfy；
#       確認 HalfEvenUnique 這條 lemma 的標頭還在；dafny translate py 之後跑 kernel_diff.py 對候選版。
t=$(now)
record g3 SKIP "$(since "$t")" 0 "TODO"

# ---- 第 4 關：AI review（gates/g4/review.py；付費）。裁決最多到 INFO：意見要人分流
t=$(now)
if [ $PAID -eq 1 ]; then
  python "$G/g4/review.py" "$WS" "$OUT/g4" > "$OUT/g4.txt" 2>&1; R="$OUT/g4"
elif [ -n "$FROZEN" ]; then R="$FROZEN"; cp "$R/g4.txt" "$OUT/g4.txt" 2>/dev/null || true
else R=""; fi
if [ -n "$R" ] && [ -f "$R/claude/meta.json" ]; then
  usd="$(python -c 'import json,sys; print(json.load(open(sys.argv[1])).get("cost_usd") or 0)' "$R/claude/meta.json")"
  record g4 INFO "$(since "$t")" "$usd" "$(($(wc -l < "$R/triage.tsv") - 1)) 則意見待分流"
else
  record g4 SKIP "$(since "$t")" 0 "沒有 --paid 也沒有 --frozen"
fi

# ---- 第 5 關：eval（讀 $RUNS 的 k 次 trial；gates/g5/analyze.py）
t=$(now)
python "$G/g5/analyze.py" "$RUNS" > "$OUT/g5.txt" 2>&1; rc=$?
case $rc in 0) v=PASS;; 1) v=WARN;; *) v=SKIP;; esac
record g5 "$v" "$(since "$t")" 0 "$(tail -1 "$OUT/g5.txt")"

# ---- 第 6 關：本機 shadow → canary（gates/g6/shadow.sh 已寫好；判定邏輯在 gates/g6/shadow_judge.py 的 TODO）
# TODO：呼叫 shadow.sh，結束碼 0 PROMOTE → PASS、3 HOLD → WARN、1 ROLLBACK → FAIL。
t=$(now)
record g6 SKIP "$(since "$t")" 0 "TODO"

# ---- 第 7 關：provenance trailer（gates/g7/provenance.sh，Ch 43 的 trailer_lint）
# TODO：呼叫 provenance.sh（有 --meta 就傳給它），trailer_lint 全部 OK 才 PASS。
t=$(now)
record g7 SKIP "$(since "$t")" 0 "TODO"

echo; column -t -s $'\t' "$OUT/stages.tsv" | cut -c1-160
if awk -F'\t' 'NR > 1 && $2 == "FAIL" {bad = 1} END {exit !bad}' "$OUT/stages.tsv"; then echo "gauntlet：BLOCK"; exit 1; fi
echo "gauntlet：沒有關卡擋下（WARN／INFO 仍要人看）"; exit 0
