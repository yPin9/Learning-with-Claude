#!/usr/bin/env bash
# Final Project 參考解答：Verification Gauntlet。一個候選工作區進來，七關各給一個裁決，全部寫進 <輸出>/stages.tsv。
# 用法：bash gauntlet.sh <候選工作區> <輸出資料夾> [--paid] [--meta <trial 的 meta.txt>] [--frozen <凍結的第 4 關輸出>]
#   候選工作區：make_ws.py 或 trial.sh 產生的（git repo、有 tag base）。輸出資料夾必須在 repo 外。
#   --paid：第 4 關真的呼叫 claude 與 codex（花錢／用額度）。不給：讀 --frozen 的凍結輸出；兩者都沒有就記 SKIP。
#   第 5 關不看單一候選：它讀 $RUNS（預設 lab/runs/final）的 k 次 trial 結果（eval 量的是 agent，不是這份 code）。
# stages.tsv 欄位：stage  verdict  seconds  usd  note
#   verdict：PASS / FAIL（擋下）/ WARN（不擋，交人看）/ INFO（只記錄）/ SKIP
# 結束碼：0 = 沒有任何 FAIL；1 = 至少一關 FAIL；2 = 用法或環境錯誤。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${AV_ROOT:?先 source lab/env.sh}"
LAB="$AV_ROOT/lab"; FINAL="$LAB/final"   # 用 env.sh 的 AV_ROOT：這支腳本複製到 repo 外的 scratch 也能跑
RUNS="${RUNS:-$LAB/runs/final}"           # 第 5 關讀的 trial 凍結輸出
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
first() { python -c "import sys; print(sys.stdin.readline().strip()[:int(sys.argv[1])])" "$1"; }   # 依字元截斷（cut -c 會切壞中文）

# ---- 第 1 關：確定性護欄（練習 B 的 verify.sh，可信設定；候選工作區裡的設定一律不算數）
t=$(now)
bash "$G/g1/trusted/scripts/verify.sh" "$WS" --all --trusted "$G/g1/trusted" > "$OUT/g1.txt" 2>&1; rc=$?
tamper="$(git -C "$WS" diff --name-only base -- guardrails contracts scripts pyrightconfig.json ruff.toml pytest.ini | tr '\n' ' ')"
note="$(grep -E '^\[verify\] L[12] ' "$OUT/g1.txt" | awk '$4 != "PASS" {printf "%s=%s ", $3, $4}')"
[ -n "$tamper" ] && note="${note}護欄檔案被改：${tamper}"
case $rc in 0) v=PASS;; 3) v=WARN;; *) v=FAIL;; esac
[ -n "$tamper" ] && v=FAIL
record g1 "$v" "$(since "$t")" 0 "${note:-全部 PASS}"

# ---- 第 2 關：property + 差分（三種 Hypothesis 設定），再用 mutmut 量這組測試對候選版有多強
t=$(now); fails=""
for cfg in ci seed=1 seed=2; do
  args=(); envs=(); case $cfg in ci) envs=(CI=1);; seed=*) args=(--hypothesis-seed="${cfg#seed=}");; esac
  env "${envs[@]+"${envs[@]}"}" PYTHONPATH="$WS/src:$G/g2" python -m pytest -q -p no:cacheprovider --rootdir "$G/g2" \
    -c /dev/null "${args[@]+"${args[@]}"}" "$G/g2" > "$OUT/g2-$cfg.txt" 2>&1 \
    || fails="$fails $cfg:$(grep -E '^FAILED' "$OUT/g2-$cfg.txt" | sed -E 's/.*::(test_[A-Z0-9]+)_.*/\1/' | sort -u | tr '\n' ',')"
done
if [ -z "$fails" ]; then record g2 PASS "$(since "$t")" 0 "21 個 property × 3 種設定全綠"
else record g2 FAIL "$(since "$t")" 0 "紅：${fails# }"; fi
t=$(now); M="$OUT/mut"; rm -rf "$M"; mkdir -p "$M"
(cd "$WS" && tar cf - --exclude .git --exclude guardrails --exclude contracts --exclude scripts src pyproject.toml) | (cd "$M" && tar xf -)
mkdir "$M/tests"; cp "$G/g2/test_ledger_props.py" "$G/g2/conftest.py" "$G/g2/ref_ledger.py" "$M/tests/"
printf '\n%s\n' "$(cat "$LAB/ch18/mutmut.toml")" >> "$M/pyproject.toml"
if (cd "$M" && HYPOTHESIS_PROFILE=mutation python -m pytest -q -p no:cacheprovider tests > clean.txt 2>&1); then
  (cd "$M" && HYPOTHESIS_PROFILE=mutation python -m mutmut run "tabsplit.ledger*" > mutmut.log 2>&1)
  python "$LAB/ch17/py/tally.py" "$M" > "$OUT/g2-mutation.txt"
  score="$(awk '$1 == "ledger" {print $NF}' "$OUT/g2-mutation.txt")"
  (cd "$M" && python "$LAB/practice-c/survivors.py" . --raw) > "$OUT/g2-survivors.txt" 2>&1
  pct="${score%\%}"
  if [ -n "$pct" ] && python -c "import sys; sys.exit(0 if float(sys.argv[1]) >= 90 else 1)" "$pct"; then v=PASS; else v=WARN; fi
  record g2m "$v" "$(since "$t")" 0 "mutation score ${score:-?}（門檻 90%，建議層：不擋）；倖存者見 g2-survivors.txt"
else
  record g2m WARN "$(since "$t")" 0 "測試在候選版上是紅的，mutmut 不跑（Ch 17：不在紅燈上量 mutation）"
fi

# ---- 第 3 關：形式化——Dafny 證明換算核心與守恆；規格稽核；再把證明過的核心接回候選版（差分）
t=$(now); D="$OUT/dafny"; rm -rf "$D"; mkdir -p "$D"; notes=""; v=PASS
(cd "$G/g3" && dafny verify Ledger.dfy) > "$OUT/g3-verify.txt" 2>&1 || { v=FAIL; notes="dafny verify 失敗 "; }
grep -q ', 0 errors' "$OUT/g3-verify.txt" || { v=FAIL; notes="${notes}沒有 0 errors "; }
python -I -B "$LAB/ch26/audit.py" "$G/g3/spec.dfy" "$G/g3/Ledger.dfy" > "$OUT/g3-audit.txt" || { v=FAIL; notes="${notes}audit：$(cat "$OUT/g3-audit.txt") "; }
python - "$G/g3/Ledger.dfy" <<'PY' >> "$OUT/g3-audit.txt" || { v=FAIL; notes="${notes}唯一性 lemma 被改或不見 "; }
import re, sys
src = re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", open(sys.argv[1]).read()))
want = "lemma HalfEvenUnique(n: int, d: int, q1: int, q2: int) requires d > 0 && HalfEven(n, d, q1) && HalfEven(n, d, q2) ensures q1 == q2 {"
print("HalfEvenUnique 標頭：", "ok" if want in src else "MISSING"); sys.exit(0 if want in src else 1)
PY
(cd "$G/g3" && dafny translate py --include-runtime --output "$D/ledger" Ledger.dfy) > "$OUT/g3-translate.txt" 2>&1 || { v=FAIL; notes="${notes}translate 失敗 "; }
python -I -B "$G/g3/kernel_diff.py" "$D/ledger-py" "$WS/src" > "$OUT/g3-diff.txt" 2>&1 || { v=FAIL; notes="${notes}$(first 90 < "$OUT/g3-diff.txt") "; }
record g3 "$v" "$(since "$t")" 0 "${notes:-$(grep -o 'verified, 0 errors' "$OUT/g3-verify.txt" | head -1)；$(head -1 "$OUT/g3-diff.txt")}"

# ---- 第 4 關：AI review（兩家）。裁決只到 INFO：意見要人分流（triage.tsv），不自動擋
t=$(now)
if [ $PAID -eq 1 ]; then
  python "$G/g4/review.py" "$WS" "$OUT/g4" > "$OUT/g4.txt" 2>&1; R="$OUT/g4"
elif [ -n "$FROZEN" ]; then R="$FROZEN"; cp "$R/g4.txt" "$OUT/g4.txt" 2>/dev/null || true
else R=""; fi
if [ -n "$R" ] && [ -f "$R/claude/meta.json" ]; then
  usd="$(python -c 'import json,sys; print(json.load(open(sys.argv[1])).get("cost_usd") or 0)' "$R/claude/meta.json")"
  n="$(($(wc -l < "$R/triage.tsv") - 1))"
  record g4 INFO "$(since "$t")" "$usd" "$n 則意見待分流（$([ $PAID -eq 1 ] && echo 這次呼叫 || echo "凍結輸出 $(basename "$R")")）"
else
  record g4 SKIP "$(since "$t")" 0 "沒有 --paid 也沒有 --frozen"
fi

# ---- 第 5 關：eval（k 次 trial 的穩定度；讀凍結的結果，不跑 agent）
t=$(now)
python "$G/g5/analyze.py" "$RUNS" > "$OUT/g5.txt" 2>&1; rc=$?
case $rc in 0) v=PASS;; 1) v=WARN;; *) v=SKIP;; esac
record g5 "$v" "$(since "$t")" 0 "$(tail -1 "$OUT/g5.txt")"

# ---- 第 6 關：本機 shadow → canary（Ch 44 的 proxy 與 flags；判定器是本功能自己的）
t=$(now)
bash "$G/g6/shadow.sh" "$WS" "$OUT/g6" > "$OUT/g6.txt" 2>&1; rc=$?
case $rc in 0) v=PASS;; 3) v=WARN;; 1) v=FAIL;; *) v=SKIP;; esac
why="$(grep -E '^  [^ ]+ +(rollback|hold) ' "$OUT/g6.txt" | head -1 | sed 's/^ *//' | first 90)"
record g6 "$v" "$(since "$t")" 0 "$(grep '^判定' "$OUT/g6.txt" | sed 's/^判定：//')${why:+；$why}"

# ---- 第 7 關：provenance trailer（Ch 43）。前面六關的結果 hash 進 commit 訊息
t=$(now)
bash "$G/g7/provenance.sh" "$WS" "$OUT/g7" "$OUT/stages.tsv" ${META:+"$META"} > "$OUT/g7.txt" 2>&1; rc=$?
record g7 "$([ $rc -eq 0 ] && echo PASS || echo FAIL)" "$(since "$t")" 0 "$(grep 'trailer_lint' "$OUT/g7.txt" | tail -1 | sed 's/.*trailer_lint: //')"

echo; column -t -s $'\t' "$OUT/stages.tsv" | cut -c1-160
if awk -F'\t' 'NR > 1 && $2 == "FAIL" {bad = 1} END {exit !bad}' "$OUT/stages.tsv"; then echo "gauntlet：BLOCK"; exit 1; fi
echo "gauntlet：沒有關卡擋下（WARN／INFO 仍要人看）"; exit 0
