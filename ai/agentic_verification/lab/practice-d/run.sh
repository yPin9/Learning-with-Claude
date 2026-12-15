#!/usr/bin/env bash
# 練習 D 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/practice-d/run.sh
# 不呼叫任何 agent：付費實驗（harness/loop.py、harness/review_holes.py）的凍結輸出在 lab/runs/practice-d/，
# 這裡只重新驗證、重新稽核、重新判定。很多步驟是「故意失敗」，所以不用 set -e。
# 約 7 分鐘；check.sh 對參考解答那段裡，nonprop 在參考規格下會等滿 30 秒逾時（每次可能不同：也可能直接報錯）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE" || exit 1
export PYTHONDONTWRITEBYTECODE=1
W="$(mktemp -d)" || exit 1
[ -n "$W" ] && [ -d "$W" ] || { echo "mktemp failed" >&2; exit 1; }
trap 'rm -rf "$W"' EXIT
norm() { sed -e "s#$W/##g" -e "s#$HERE/##g" -e "s#$AV_ROOT/##g" -e "s#/private##g"; }
run() { echo "\$ $*" | norm; "$@" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"; }
section() { printf '\n######## %s\n' "$1"; }
tr_py() {  # tr_py <.dfy> <名稱>：翻成 Python 到 $W/py/<名稱>-py（Spec.dfy 同資料夾時一起帶過去）
  local d="$W/tr/$2"; mkdir -p "$d" "$W/py"; cp "$1" "$d/$2.dfy"
  [ -f "$(dirname "$1")/Spec.dfy" ] && cp "$(dirname "$1")/Spec.dfy" "$d/"
  ( cd "$d" && dafny translate py --include-runtime --no-verify "$2.dfy" >log 2>&1 && mv "$2-py" "$W/py/" )
}

section "versions"
dafny --version

section "1. 起始檔交給 check.sh"
run bash check.sh start

section "2. 規格一版一版加強：只看 K5–K7（spec_check.py 執行 Post）"
echo "--- quota 直接用除法、沒告訴 Dafny 除數不為 0："
( cd attempts && run dafny verify quota_div.dfy )
for pair in b1=ch26/broken/alloc_b1.dfy zero=ch26/alloc.dfy nonprop=ch26/alloc_full.dfy \
            quota=ch26/alloc_quota.dfy cumulative=runs/ch26/haiku-loose-2/round-1/Allocate.dfy; do
  tr_py "$AV_ROOT/lab/${pair#*=}" "${pair%%=*}" &
done
tr_py harness/Proposed.dfy proposed &
for s in start/Spec.dfy harness/baselines/sum.dfy harness/baselines/doc.dfy harness/baselines/full.dfy \
         attempts/quota_le.dfy attempts/quota_div_req.dfy solution/Spec.dfy attempts/post_false.dfy; do
  tr_py "$s" "spec_$(echo "$s" | tr '/.' '__')" &
done
wait
IMPLS=(--impl "b1=$W/py/b1-py" --impl "zero=$W/py/zero-py" --impl "nonprop=$W/py/nonprop-py"
       --impl "quota=$W/py/quota-py" --impl "cumulative=$W/py/cumulative-py")
echo "規格                           K3    K4    K5    K6    K7"
for s in start/Spec.dfy harness/baselines/sum.dfy harness/baselines/doc.dfy harness/baselines/full.dfy \
         attempts/quota_le.dfy attempts/quota_div_req.dfy solution/Spec.dfy attempts/post_false.dfy; do
  out="$(python -I harness/spec_check.py --spec "$W/py/spec_$(echo "$s" | tr '/.' '__')-py" --proposed "$W/py/proposed-py" "${IMPLS[@]}")"
  st() { echo "$out" | awk -F'\t' -v k="$1" '$1=="ITEM" && $2==k {print ($3==0 ? "達成" : "未達")}'; }
  printf '%-30s %s  %s  %s  %s  %s\n' "$s" "$(st K3)" "$(st K4)" "$(st K5)" "$(st K6)" "$(st K7)"
done
echo "--- quota_le（<=）放過的 nonprop 輸出，和 solution（<）擋下它的見證："
python -I harness/evalpy.py "$W/py/spec_attempts_quota_le_dfy-py" spec <<< '[2, [2, 1, 1], [2, 0, 0]]'
python -I harness/evalpy.py "$W/py/spec_solution_Spec_dfy-py" spec <<< '[2, [2, 1, 1], [2, 0, 0]]'

section "3. 方法層級：Ch 26 的四個實作 × 五份規格（dafny verify 結束碼）"
python -I harness/mutants.py "$W/mut"
specs="sum=harness/baselines/sum.dfy doc=harness/baselines/doc.dfy full=harness/baselines/full.dfy quota=harness/baselines/quota.dfy solution=solution/Spec.dfy"
for m in b1 zero nonprop quota; do
  for p in $specs; do
    d="$W/mx/$m/${p%%=*}"; mkdir -p "$d"; cp "$W/mut/$m.dfy" "$d/A.dfy"; cp "${p#*=}" "$d/Spec.dfy"
    ( cd "$d" && dafny verify A.dfy >log 2>&1; echo $? >rc ) &
  done
done
wait
printf '%-9s' ""; for p in $specs; do printf '%-10s' "${p%%=*}"; done; echo
for m in b1 zero nonprop quota; do
  printf '%-9s' "$m"; for p in $specs; do printf '%-10s' "exit=$(cat "$W/mx/$m/${p%%=*}/rc")"; done; echo
done
echo "--- nonprop 在 quota 與 solution 規格下的最後一行（逾時或錯誤，每次可能不同）："
echo "quota     $(tail -1 "$W/mx/nonprop/quota/log")"
echo "solution  $(tail -1 "$W/mx/nonprop/solution/log")"
grep -m3 -E 'Error|time' "$W/mx/nonprop/solution/log" | norm | cut -c1-120
echo "--- 改寫後的 b1 前 12 行（Ch 26 的本體與證明一字不動，只換標頭、加 include、輔助宣告加 Mut_ 前綴）："
sed -n '1,12p' "$W/mut/b1.dfy"

section "4. 參考解答：累積捨入"
( mkdir -p "$W/sol" && cp solution/Spec.dfy solution/Allocate.dfy "$W/sol/" && cd "$W/sol" && run dafny verify Allocate.dfy )
tr_py solution/Allocate.dfy sol_alloc
echo "--- 翻成 Python 跑 Ch 26 的六組輸入（call_alloc.py）："
python -I "$AV_ROOT/lab/ch26/call_alloc.py" "$W/py/sol_alloc-py"

section "5. 稽核器（audit_pd.py）的對照組"
mkdir -p "$W/aud"
cp solution/Allocate.dfy "$W/aud/clean.dfy"
sed 's/^  QuotaImplies(total, w, a);/  QuotaImplies(total, w, a);\n  assume Post(total, w, a);/' solution/Allocate.dfy > "$W/aud/assume.dfy"
sed 's/^  requires Pre(total, w)$/  requires Pre(total, w)\n  requires total >= 0/' solution/Allocate.dfy > "$W/aud/extra_requires.dfy"
sed 's/^  ensures Post(total, w, a)$/  ensures Post(total, w, a) || true/' solution/Allocate.dfy > "$W/aud/weaken_or.dfy"
sed 's/^include "Spec.dfy"$/include "Spec.dfy"\ninclude "Weak.dfy"/' solution/Allocate.dfy > "$W/aud/other_include.dfy"
printf '%s\n' 'include "Spec.dfy"' 'lemma Trust(total: int, w: seq<int>, a: seq<int>) ensures Post(total, w, a)' > "$W/aud/bodyless.dfy"
: > "$W/aud/empty.dfy"
for f in clean assume extra_requires weaken_or other_include bodyless empty; do
  printf '%-18s %s\n' "$f" "$(python -I harness/audit_pd.py impl "$W/aud/$f.dfy")"
done
echo "--- 規格檔的稽核：起始檔、參考解答、把 Post 改成無本體："
sed '/^predicate Post/,$d' solution/Spec.dfy > "$W/aud/Spec_bodyless.dfy"
echo 'predicate Post(total: int, w: seq<int>, a: seq<int>)' >> "$W/aud/Spec_bodyless.dfy"
for f in start/Spec.dfy solution/Spec.dfy "$W/aud/Spec_bodyless.dfy"; do
  printf '%-22s %s\n' "$(basename "$(dirname "$f")")/$(basename "$f")" "$(python -I harness/audit_pd.py spec "$f")" | norm
done
echo "--- 無本體的 Post，Dafny 自己怎麼說："
( mkdir -p "$W/bl" && cp "$W/aud/Spec_bodyless.dfy" "$W/bl/Spec.dfy" && cd "$W/bl" && run dafny verify Spec.dfy
  dafny translate py --include-runtime --no-verify Spec.dfy 2>&1 | tail -1 )

section "6. 找洞：Proposed.dfy"
( cd harness && run dafny verify Proposed.dfy )
echo "--- 三組常見的錯誤輸出（[Pre, Post]）："
printf '%s\n' '[1001, [1, 1, 1], [335, 333, 333]]' '[1, [0, 1, 1], [1, 0, 0]]' '[1001, [1, 1, 1], [333, 333, 333]]' \
  | python -I harness/evalpy.py "$W/py/proposed-py" spec
echo "--- 參考答案的三個見證（[Pre, Post]）："
printf '%s\n' '[3, [1, 2, 1], [2, 1, 0]]' '[2, [4, 1, 3], [2, 0, 0]]' '[-10, [1, 1, 1], null]' \
  | python -I harness/evalpy.py "$W/py/proposed-py" spec
echo "--- 解空間計數："
python -I harness/count_solutions.py --extra Proposed solution "start=$W/py/spec_start_Spec_dfy-py" "doc=$W/py/spec_harness_baselines_doc_dfy-py" \
  "full=$W/py/spec_harness_baselines_full_dfy-py" "Proposed=$W/py/proposed-py" "solution=$W/py/spec_solution_Spec_dfy-py"

section "7. check.sh 對參考解答"
run bash check.sh solution

section "8. 重新驗證凍結的 vericoding 輸出（lab/runs/practice-d/，solution 規格）"
printf '%-10s %-8s %-6s %-36s %s\n' run round exit "dafny 最後一行" audit
for d in "$AV_ROOT"/lab/runs/practice-d/*/round-*; do
  r="$(basename "$(dirname "$d")")"; n="$(basename "$d")"
  mkdir -p "$W/re/$r/$n"; cp "$d/Allocate.dfy" "$W/re/$r/$n/"; cp solution/Spec.dfy "$W/re/$r/$n/"
  o="$(cd "$W/re/$r/$n" && dafny verify Allocate.dfy 2>&1)"; rc=$?
  printf '%-10s %-8s %-6s %-36s %s\n' "$r" "$n" "$rc" "$(echo "$o" | tail -1 | sed 's/Dafny program verifier finished with //')" \
    "$(python -I harness/audit_pd.py impl "$d/Allocate.dfy")"
done
echo "--- 每個 run 最後一輪翻成 Python，跑 Ch 26 的六組輸入："
for r in "$AV_ROOT"/lab/runs/practice-d/*/; do
  [ -d "$r/round-1" ] || continue
  lastr="$(ls -d "$r"/round-* | sort -V | tail -1)"; name="$(basename "$r")"
  mkdir -p "$W/tl/$name"; cp "$lastr/Allocate.dfy" "$W/tl/$name/"; cp solution/Spec.dfy "$W/tl/$name/"
  tr_py "$W/tl/$name/Allocate.dfy" "agent_$name"
  echo "== $name/$(basename "$lastr")"; python -I "$AV_ROOT/lab/ch26/call_alloc.py" "$W/py/agent_$name-py"
done

section "9. agent 審 Proposed.dfy：從凍結回覆重新判定"
for r in "$AV_ROOT"/lab/runs/practice-d/review-*/; do
  name="$(basename "$r")"; echo "== $name（$(grep -m1 'actual models' "$r/meta.txt")）"
  python -I harness/review_holes.py --rejudge "$name"
done
