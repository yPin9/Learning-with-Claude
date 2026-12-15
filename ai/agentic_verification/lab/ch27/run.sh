#!/usr/bin/env bash
# Ch 27 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch27/run.sh
#
# 不呼叫任何 agent。Verus、Lean 的輸出是決定性的；Python 的 Hypothesis 搜尋用 derandomize=True、
# 不用資料庫，所以反例每次相同（改了 spec_audit_test.py 的內容才會變，見 Ch 15 的字面常數收集）。
# 很多指令是「故意失敗」的範例，所以不用 set -e；每段印出 exit code。
# lean 會讀寫 ELAN_HOME（env.sh 已導向 .toolchain）；結尾跑 home-diff 確認沒寫家目錄。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
unset CI   # CI 變數會讓 Hypothesis 自動切到 ci profile（見 Ch 15）
SCRATCH=/tmp/av-scratch/ch27
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"
export HYPOTHESIS_STORAGE_DIRECTORY="$SCRATCH/hyp"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE/tabsplit/src"
bash "$AV_ROOT/lab/tools/home-diff.sh" mark >/dev/null

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s#$HERE/##g" -e "s#$SCRATCH/##g" -e "s#$AV_ROOT#\$AV_ROOT#g"; }
v() { (cd "$HERE/verus" && verus "$@" 2>&1 | clean; echo "exit=${PIPESTATUS[0]}"); }
l() { (cd "$HERE/lean" && lean "$@" 2>&1 | clean; echo "exit=${PIPESTATUS[0]}"); }

section "versions"
verus --version 2>&1 | head -2
lean --version
python --version; python -c "import hypothesis; print('hypothesis', hypothesis.__version__)"

section "1. Verus abs：沒有 requires → 溢位"
v abs_overflow.rs

section "1b. 普通 rustc：abs(i32::MIN) 在 debug 與 release"
rustc --version
rustc -o "$SCRATCH/neg_dbg" "$HERE/rust/neg.rs" && "$SCRATCH/neg_dbg" 2>&1 | grep -v "^thread\|RUST_BACKTRACE"; echo "debug exit=${PIPESTATUS[0]}"
rustc -O -o "$SCRATCH/neg_rel" "$HERE/rust/neg.rs" && "$SCRATCH/neg_rel"; echo "release exit=$?"

section "2. Verus abs：加上 requires"
v abs.rs

section "3. Verus abs：呼叫端違反 requires"
sed 's|// let b|let b|' "$HERE/verus/abs.rs" > "$SCRATCH/abs_min.rs"
(cd "$SCRATCH" && verus abs_min.rs 2>&1 | clean; echo "exit=${PIPESTATUS[0]}")

section "4. Verus 送給 Z3 的查詢（abs_overflow 的 abs，節錄）"
(cd "$HERE/verus" && verus abs_overflow.rs --log smt --log-dir "$SCRATCH/smtlog" >/dev/null 2>&1)
awk '/^;; Function-Def abs_overflow::abs$/{p=1} p{print} /^\(pop\)$/{if(p) exit}' "$SCRATCH/smtlog/root.smt2"

section "4b. Verus：exec 的 / 和 spec 的 / 不是同一個運算"
v div_mismatch.rs

section "4c. Verus：i64::div_euclid 沒有規格"
v div_euclid.rs

section "5. Verus split：B1（弱規格：長度 + 總和）與修正版（強規格：+ fair）都驗證通過"
v split.rs

section "5b. 拿掉 floor_divmod 對 total 的範圍限制 → 溢位"
mkdir -p "$SCRATCH/nobounds"
sed 's/requires 1 <= n <= 1000, -1_000_000_000 <= t <= 1_000_000_000,/requires 1 <= n <= 1000,/' "$HERE/verus/common.rs" > "$SCRATCH/nobounds/common.rs"
cp "$HERE/verus/split.rs" "$SCRATCH/nobounds/"
(cd "$SCRATCH/nobounds" && verus split.rs 2>&1 | grep -A4 "overflow"; verus split.rs 2>&1 | grep "verification results")

section "6. 編譯 split.rs 並執行（main 在 verus! 外面，不驗證）"
(cd "$HERE/verus" && verus split.rs --compile -o "$SCRATCH/split_bin" >/dev/null 2>&1) && "$SCRATCH/split_bin"

section "7. Verus 弱規格（ensures true、只驗長度、同源）：全部驗證通過"
v hacks.rs

section "8. Verus 加強規格：B1 + fair → 驗證失敗"
v strong_b1.rs

section "9. Verus：spec 函式不能呼叫 exec 函式"
v spec_calls_exec.rs

section "10. Verus：external_body 作弊，以及 --no-cheating"
v cheat.rs
v --no-cheating cheat.rs
v --no-cheating split.rs
v --no-cheating hacks.rs

section "11. Lean：修正版的長度、總和、公平性"
l Split.lean

section "12. Lean：B1 的弱規格證得過，具體反例用 decide"
l B1.lean

section "13. Lean：公平性定理套在 B1 上 → omega 失敗"
l B1Fair.lean

section "14. Lean：四種假證明，以及 #print axioms"
l Hacks.lean

section "15. Lean：把空洞定理套到具體輸入上"
l Vacuity.lean

section "16. Python：規格 mutation 矩陣（含 tabsplit 副本的 allocate）"
(cd "$HERE/py" && python spec_audit_test.py matrix)

section "17. Python：規格的 PBT（拿意圖找規格放行的輸出）"
(cd "$HERE/py" && python spec_audit_test.py intent)

section "18. Python：小輸入下每份規格的解空間"
(cd "$HERE/py" && python spec_audit_test.py space)

section "19. tabsplit 副本的原始測試仍然全綠"
(cd "$HERE/tabsplit" && python -m pytest -q -p no:cacheprovider 2>&1 | tail -1)

section "home-diff"
bash "$AV_ROOT/lab/tools/home-diff.sh" check
