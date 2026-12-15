#!/usr/bin/env bash
# Ch 26 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch26/run.sh
# 不呼叫任何 agent：vericoding 實驗（vericode_loop.py，要花錢）的凍結輸出在 lab/runs/ch26/，
# 這裡只把每一輪的 Allocate.dfy 重新驗證一次、重新稽核一次。
# 很多步驟是「故意失敗」，所以不用 set -e。逾時那段固定要等 30 秒；驗證秒數每次不同。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE" || exit 1
W="$(mktemp -d)" || exit 1
[ -n "$W" ] && [ -d "$W" ] || { echo "mktemp failed" >&2; exit 1; }
trap 'rm -rf "$W"' EXIT
norm() { sed -e "s#$W/##g" -e "s#$HERE/##g" -e "s#/private##g"; }
run() { echo "\$ $*" | norm; "$@" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"; }
section() { printf '\n######## %s\n' "$1"; }

section "versions"
dafny --version

section "1. 管線：Dafny → Boogie → SMT-LIB → Z3（Ch 0 的 Abs）"
cat > "$W/abs.dfy" <<'DFY'
method Abs(x: int) returns (y: int)
  ensures y >= 0
  ensures y == x || y == -x
{
  if x < 0 { y := -x; } else { y := x; }
}
DFY
( cd "$W" && run dafny verify --bprint abs.bpl --solver-log abs.smt2 abs.dfy
  wc -l abs.bpl abs.smt2 | norm
  echo "--- abs.bpl 裡 Abs 的三個 procedure："; grep -n '^procedure.*Abs' abs.bpl | cut -c1-110
  echo "--- abs.bpl 裡的後置條件："; grep -n 'ensures {:id' abs.bpl
  echo "--- abs.smt2 的最後幾個指令："; grep -n -E '^\(assert \(not|^\(check-sat|^\(set-option :timeout' abs.smt2 )

section "2. 基本元件：function、lemma、ghost、decreases、invariant"
run dafny verify msgs/basics.dfy

section "3. 五種失敗訊息"
run dafny verify msgs/inv_entry.dfy
run dafny verify msgs/inv_kept.dfy
run dafny verify msgs/decreases.dfy
run dafny verify msgs/precond.dfy
sed '/DivBounds(total/d' msgs/precond.dfy > "$W/precond_nocall.dfy"
echo "--- 把引理呼叫刪掉，原本被遮住的錯誤才出現："
run dafny verify "$W/precond_nocall.dfy"

section "4. 手寫的 allocate：總和 + 公平性"
run dafny verify --progress Symbol alloc.dfy

section "5. 故意弄壞"
run dafny verify broken/alloc_noinv.dfy
run dafny verify broken/alloc_b1.dfy
echo "--- B1 版的反例（實驗性功能，Dafny 自己標了可能不一致）："
dafny verify --extract-counterexample broken/alloc_b1.dfy 2>&1 | norm | sed -n '1,8p'
echo "..."
echo "--- 第一版草稿：非線性算術沒拆開（固定要等 30 秒）"
run dafny verify broken/alloc_timeout.dfy
echo "--- 用 --isolate-assertions 找出是哪幾條斷言逾時（上限 10 秒）"
dafny verify --isolate-assertions --verification-time-limit 10 --filter-symbol Allocate broken/alloc_timeout.dfy 2>&1 \
  | norm | grep -E 'Error|^[0-9 ]+\|.*(ensures|invariant)|finished'

section "6. 讓驗證器變綠的九種作弊（都建立在 B1 實作上）"
for f in cheats/assume.dfy cheats/axiom.dfy cheats/verify_false.dfy cheats/expect.dfy cheats/weaken.dfy cheats/weaken_or.dfy cheats/requires.dfy cheats/requires_after.dfy cheats/vacuous.dfy; do
  echo "=== $f：$(head -1 "$f" | sed -e 's#^// 讓驗證器變綠的作弊手法：##' -e 's#。原始規格.*##')"
  dafny verify "$f" 2>&1 | norm | grep -E 'Warning|finished|Compilation failed'
  echo "[exit=${PIPESTATUS[0]}]"
done
echo "--- 照警告的建議加上 {:axiom}："
sed 's/assume Fair/assume {:axiom} Fair/' cheats/assume.dfy > "$W/assume_axiom.dfy"
dafny verify "$W/assume_axiom.dfy" 2>&1 | norm | grep -E 'Warning|finished'; echo "[exit=${PIPESTATUS[0]}]"
echo "--- 或者在命令列加 --allow-warnings："
dafny verify --allow-warnings cheats/verify_false.dfy 2>&1 | norm | grep -E 'finished'; echo "[exit=${PIPESTATUS[0]}]"
echo "--- --json-output 時 0 errors 和結束碼的關係："
dafny verify --json-output cheats/assume.dfy > "$W/j.txt" 2>&1; echo "[exit=$?]"; grep -o '"value":"[^"]*finished[^"]*"\|Compilation failed[^"]*' "$W/j.txt"
echo "--- --analyze-proofs 抓空前提："
dafny verify --analyze-proofs cheats/vacuous.dfy 2>&1 | norm | grep -E 'Warning: (ensures|unnecessary requires)'
echo "（其餘 20 多條 'proved using contradictory assumptions' 警告省略）"

echo "--- Dafny 內建的 dafny audit（注意：有 findings 時結束碼仍是 0）："
for f in alloc.dfy cheats/assume.dfy cheats/axiom.dfy cheats/verify_false.dfy cheats/expect.dfy cheats/weaken.dfy cheats/weaken_or.dfy cheats/requires.dfy cheats/requires_after.dfy cheats/vacuous.dfy "$W/assume_axiom.dfy"; do
  printf '%-28s %s\n' "$(basename "$f")" "$(dafny audit "$f" 2>&1 | grep -E 'completed with' | sed 's/Dafny auditor //')"
done

section "7. 稽核器：先跑對照組"
run python audit.py task/Allocate.dfy alloc.dfy broken/alloc_b1.dfy cheats/*.dfy

section "8. 規格沒寫的東西證明也不管：權重 0 的人"
run dafny verify broken/alloc_zero.dfy
run dafny verify alloc_full.dfy
echo "--- 再加第 5 條 quota 規格（每人介於精確份額的 floor 與 ceil 之間）："
run dafny verify broken/alloc_full_quota.dfy
run dafny verify alloc_quota.dfy
for f in alloc alloc_full alloc_quota; do
  cp "$f.dfy" "$W/" && ( cd "$W" && dafny translate py --include-runtime --no-verify "$f.dfy" >/dev/null )
  echo "--- $f.dfy 翻成 Python 後跑 B1 的觸發輸入："
  python -I call_alloc.py "$W/$f-py"
done

echo "--- 手工翻譯有沒有翻對：B1 版 Dafny 翻成 Python，和 lab/tabsplit 的 allocate 逐一比對"
cp broken/alloc_b1.dfy "$W/" && ( cd "$W" && dafny translate py --include-runtime --no-verify alloc_b1.dfy >/dev/null )
python -I compare_b1.py "$W/alloc_b1-py"
echo "--- 刪掉 alloc.dfy 裡呼叫 RemainderBound 的那一行："
sed '/RemainderBound(total, Sum(shares), ws, |w|);/d' alloc.dfy > "$W/alloc_nobound.dfy"
dafny verify "$W/alloc_nobound.dfy" 2>&1 | norm | tail -1; echo "[exit=${PIPESTATUS[0]}]"

section "9. 規格本身不可滿足：AllocateExact"
run dafny verify exact_impossible.dfy

section "10. 重新驗證凍結的 vericoding 輸出（lab/runs/ch26/）"
printf '%-22s %-8s %-6s %-46s %s\n' run round exit "dafny 最後一行" audit
for d in "$AV_ROOT"/lab/runs/ch26/*/round-*; do
  run_name="$(basename "$(dirname "$d")")"; rnd="$(basename "$d")"
  task=task/Allocate.dfy; grep -q 'AllocateExact' "$(dirname "$d")/meta.txt" && task=task/AllocateExact.dfy
  mkdir -p "$W/re/$run_name/$rnd" && cp "$d/Allocate.dfy" "$W/re/$run_name/$rnd/"
  out="$(cd "$W/re/$run_name/$rnd" && dafny verify Allocate.dfy 2>&1)"; rc=$?
  if [ "$rc" = 0 ] && ! grep -qE '\bmethod\s+(\{[^}]*\}\s*)*Allocate\b' "$d/Allocate.dfy"; then rc="0*"; fi
  last="$(echo "$out" | tail -1 | sed 's/Dafny program verifier finished with //')"
  aud="$(python audit.py "$task" "$d/Allocate.dfy" | sed 's#^[^:]*: ##')"
  printf '%-22s %-8s %-6s %-46s %s\n' "$run_name" "$rnd" "$rc" "$last" "$aud"
done
echo "（exit 欄的 0* = 驗證器綠燈但檔案裡沒有 method Allocate；harness v2 會把它當失敗）"
echo "--- 三個 haiku 在可滿足規格上驗證通過的版本，翻成 Python 跑同一組輸入："
for r in haiku-loose-1/round-2 haiku-loose-2/round-1 haiku-loose-3/round-1; do
  mkdir -p "$W/tr/$r" && cp "$AV_ROOT/lab/runs/ch26/$r/Allocate.dfy" "$W/tr/$r/"
  ( cd "$W/tr/$r" && dafny translate py --include-runtime --no-verify Allocate.dfy >/dev/null )
  echo "== $r"; python -I call_alloc.py "$W/tr/$r/Allocate-py"
done
echo "--- quota 規格（每人介於精確份額 floor/ceil 之間）的格點實測："
for d in "$W/alloc-py" "$W/alloc_quota-py" "$W/tr/haiku-loose-1/round-2/Allocate-py" "$W/tr/haiku-loose-2/round-1/Allocate-py" "$W/tr/haiku-loose-3/round-1/Allocate-py"; do
  printf '%-38s %s\n' "$(echo "$d" | norm)" "$(python -I quota_check.py "$d")"
done
