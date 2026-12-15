#!/usr/bin/env bash
# Ch 25 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch25/run.sh          # 預設：寫作時約 6 分鐘（load 6–35）
#       FULL=1 bash ai/agentic_verification/lab/ch25/run.sh   # 另跑「寬界限」那個會逾時的 harness（寫作時共約 8 分鐘）
#
# 決定性：
# - Kani/CBMC 的 VERIFICATION 結果（SUCCESSFUL / FAILED、哪個檢查失敗）每次相同。
# - 反例的具體數值（concrete playback）是 SAT solver 找到的「某一個」解，連續兩次執行也可能不同
#   （寫作時 B1、B5 的反例每次都不一樣）；CBMC 的 --trace 在寫作時三次都相同，但同樣不保證。
# - 驗證時間每次不同，而且受機器負載影響很大。本章引用的時間是 2026-12-10 在
#   Apple M 系列（10 核）上、同時有其他章節的 Kani/CBMC/Python 工作在跑時量的
#   （每段開頭印出當時的 load average，寫作時在 6–47 之間）。在空閒機器上應該更快。
# Kani 的建置輸出在 rs/target/（已在 .gitignore），CBMC 的中間檔放 /tmp/av-scratch/ch25。
# 很多指令是「故意失敗」的範例，所以不用 set -e。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
SCRATCH=/tmp/av-scratch/ch25
mkdir -p "$SCRATCH"

section() { printf '\n######## %s   [load: %s]\n' "$1" "$(uptime | sed 's/.*load averages*: //')"; }
# 只留下結果相關的行；Kani 的完整輸出很長（每個自動檢查一段）
kani_summary() { grep -E "Failed Checks|VERIFICATION|Verification Time|timed out|^ \*\* "; }
kh() { # kh <harness> [其他 cargo kani 旗標]：跑一個 harness 並記錄牆鐘時間
  local h="$1"; shift
  local t0=$SECONDS
  (cd "$HERE/rs" && cargo kani --harness "proofs::$h" --exact "$@" 2>&1)
  echo "wall: $((SECONDS - t0))s"
}
playback_vals() { sed -n '/concrete_vals/,/];/p' | grep -E '//|vec!\['; }

section "0. versions"
cargo kani --version
cbmc --version
(cd "$HERE/rs" && cargo kani --help | grep -A1 -- '--solver <SOLVER>' | tail -1 | sed 's/^ *//')

section "1. 不寫斷言：只靠 Kani 自動加的檢查（alloc_no_panic）"
kh alloc_no_panic -Z concrete-playback --concrete-playback=print | tee "$SCRATCH/k1.txt" | kani_summary
echo "-- concrete playback 的輸入值"; playback_vals < "$SCRATCH/k1.txt"
grep '^wall' "$SCRATCH/k1.txt"

section "2. 公平性（B1）：alloc_b1_fair"
kh alloc_b1_fair -Z concrete-playback --concrete-playback=print | tee "$SCRATCH/k2.txt" | kani_summary
echo "-- concrete playback 的輸入值"; playback_vals < "$SCRATCH/k2.txt"
grep '^wall' "$SCRATCH/k2.txt"

section "3. 反例改寫成一般測試（stable cargo test，不需要 Kani）"
(cd "$HERE/rs" && cargo test -q 2>&1 | grep -E "test result|panicked|FAILED")

section "4. 修正版 allocate_fixed：界限越寬越貴"
for h in fixed_w111 fixed_w011 fixed_sym_small; do
  echo "== $h"; kh "$h" | kani_summary
done

section "5. 假設寫錯：vacuous"
kh vacuous --output-format terse | grep -E "reached|fairness|VERIFICATION|^ \*\*|SATISFIED|UNSAT|UNREACHABLE"

section "6. settle（B5）：settle_b5（最慢的一段，數分鐘）"
kh settle_b5 -Z concrete-playback --concrete-playback=print --verbose > "$SCRATCH/k6.txt"
kani_summary < "$SCRATCH/k6.txt" | grep -v "^ \*\* "
echo "-- CBMC 統計（--verbose）"
grep -m1 "Runtime Symex" "$SCRATCH/k6.txt"; grep -m1 "size of program expression" "$SCRATCH/k6.txt"
grep -m1 -E "^[0-9]+ variables, [0-9]+ clauses" "$SCRATCH/k6.txt"
echo "-- concrete playback 的輸入值"; playback_vals < "$SCRATCH/k6.txt"
grep '^wall' "$SCRATCH/k6.txt"

section "7. 界限少 1：settle_fixed_unwind4 vs settle_fixed_ok"
echo "== settle_fixed_unwind4"; kh settle_fixed_unwind4 | kani_summary
echo "== settle_fixed_ok"; kh settle_fixed_ok | kani_summary

if [ "${FULL:-0}" = 1 ]; then
  section "8.（FULL）寬界限：fixed_sym_wide，120 秒逾時"
  kh fixed_sym_wide -Z unstable-options --harness-timeout 120s | kani_summary
fi

# ---------------- CBMC：直接驗 C ----------------
C="$HERE/c/split.c"
cb() { (cd "$HERE/c" && cbmc split.c "$@" 2>&1); }
cb_summary() { grep -E "FAILURE|VERIFICATION|failed \(|unwinding assertion"; }

section "9. CBMC：沒給 --unwind（10 秒後由 perl alarm 中止）"
(cd "$HERE/c" && perl -e 'alarm shift; exec @ARGV' 10 cbmc split.c --function harness_heap --verbosity 9 > "$SCRATCH/nounwind.txt" 2>&1) 2>/dev/null
echo "exit: $?（142 = 128 + 14，被 SIGALRM 中止）"
grep -c "Unwinding loop split.0" "$SCRATCH/nounwind.txt" | sed 's/^/展開次數：/'
grep "Unwinding loop split.0" "$SCRATCH/nounwind.txt" | tail -1 | cut -c1-60
cb --function harness_heap --show-loops | grep -A1 "^Loop"

section "10. CBMC：--unwind 3、5、6（harness_heap）"
for u in 3 5 6; do echo "== --unwind $u"; cb --function harness_heap --unwind "$u" | cb_summary; done
echo "== 同一次執行（--unwind 6）也列出另一個 harness 的性質：從 harness_heap 走不到，照樣 SUCCESS"
cb --function harness_heap --unwind 6 | grep "^\[harness_array\.assertion"

section "11. CBMC：harness_array --unwind 6 --trace（負數零頭）"
cb --function harness_array --unwind 6 --trace > "$SCRATCH/trace.txt"
grep -E "FAILURE|VERIFICATION|failed \(" "$SCRATCH/trace.txt"
grep -E "^  (total|n|sum)=" "$SCRATCH/trace.txt" | sed 's/ (.*//' | awk '!seen[$0]++'

section "12. CBMC：修正版（-DFIXED）與界限"
for u in 6 5 4; do echo "== -DFIXED harness_array --unwind $u"; cb -DFIXED --function harness_array --unwind "$u" | cb_summary; done
echo "== -DFIXED harness_heap --unwind 5"; cb -DFIXED --function harness_heap --unwind 5 | cb_summary

section "13. CBMC：把檢查關掉"
echo "== 明確寫出 --bounds-check --pointer-check（6.11 預設就開）"
cb --function harness_heap --unwind 6 --bounds-check --pointer-check | cb_summary
echo "== --no-pointer-check"
cb --function harness_heap --unwind 6 --no-pointer-check | cb_summary
echo "== 有 bug 的版本，--unwind 2 --no-unwinding-assertions"
cb --function harness_array --unwind 2 --no-unwinding-assertions | cb_summary

section "14. 那個 SUCCESSFUL 有沒有走到斷言？（在 /tmp 的副本插一個 assert(0)）"
python - "$C" "$SCRATCH/reach.c" <<'EOF'
import sys
s = open(sys.argv[1]).read()
s = s.replace('    int64_t sum = 0;', '    __CPROVER_assert(0, "reached");\n    int64_t sum = 0;', 1)
open(sys.argv[2], 'w').write(s)
EOF
for f in "" -DFIXED; do
  echo "== ${f:-有 bug 的版本}，--unwind 2 --no-unwinding-assertions"
  cbmc "$SCRATCH/reach.c" $f --function harness_array --unwind 2 --no-unwinding-assertions --trace 2>&1 \
    | grep -E "reached:|VERIFICATION|^  n=" | sed 's/ (.*//' | awk '!seen[$0]++'
done
