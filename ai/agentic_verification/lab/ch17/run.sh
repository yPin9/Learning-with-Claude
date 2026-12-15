#!/usr/bin/env bash
# Ch 17 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch17/run.sh       （全部跑完約 5 分鐘，cargo-mutants 佔大半）
#
# 寫入的位置：
#   - lab/ch17/py/tabsplit/mutants/      mutmut 的工作目錄（課程 .gitignore 已忽略 mutants/）
#   - /tmp/av-scratch/ch17/              測試變體的 mutmut 副本、cargo-mutants 的 mutants.out
#   - lab/ch17/ts/reports/、node_modules/.vite*、.stryker-tmp/   Stryker 與 vitest 的產物，腳本結束前刪掉
# 這支腳本不執行任何 git 寫入指令；結尾的保險絲只確認課程 repo 的 HEAD 沒變。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
SCRATCH=/tmp/av-scratch/ch17
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
mkdir -p "$SCRATCH"

section() { printf '\n######## %s\n' "$1"; }
# mutmut 的進度列用 \r 覆寫同一行；換成換行後只留最後兩行（最終計數與速度）
mutmut_run() { mutmut run "$@" 2>&1 | tr '\r' '\n' | grep -v '^\s*$' | tail -2; }

section "versions"
echo "--- 不在專案目錄（猜不到 source_paths）時的 mutmut"
(cd "$SCRATCH" && mutmut --version 2>&1 | tail -1)
(cd "$HERE/py/tabsplit" && mutmut --version)
"$AV_ROOT/lab/node_modules/.bin/stryker" --version
cargo mutants --version

section "1. mutmut：tabsplit 副本，原始測試"
cd "$HERE/py/tabsplit"
sed -n '/\[tool.mutmut\]/,$p' pyproject.toml
rm -rf mutants
start=$SECONDS
mutmut_run
echo "wall: $((SECONDS - start)) s（每次可能不同）"
python ../tally.py
python ../../durations.py mutmut .
echo "--- 不刪 mutants/ 再跑一次：結果全部重用"
start=$SECONDS; mutmut_run; echo "wall: $((SECONDS - start)) s"
echo "--- parse 的倖存者 #3 在沒有 for 子句的輸入上"
python ../b7_probe.py .
echo "--- mutmut 改寫後的 settle.py：trampoline 與 mutant 函式"
grep -n -E '^(from mutmut.mutation.trampoline import wrap|mutants_x_settle__mutmut:|@_mutmut_mutated|def (settle|x_settle__mutmut_(orig|1|59))\(|mutants_x_settle__mutmut\[.x_settle__mutmut_59)' mutants/src/tabsplit/settle.py
grep -c '^def x_settle__mutmut_' mutants/src/tabsplit/settle.py
echo "--- settle 的倖存者"
mutmut results 2>&1 | grep settle
for m in settle.x_settle__mutmut_47 settle.x_settle__mutmut_54 allocate.x_allocate__mutmut_27; do
  mutmut show "tabsplit.$m" 2>&1 | grep -E '^(#|[-+] )'
done

section "2. 同一份 mutants，換 settle 的測試"
variant() {  # variant <名稱> <要放進 tests/ 的檔案...>：第一個檔案取代 tests/test_settle.py
  local name=$1; shift
  local w="$SCRATCH/py-$name"
  rm -rf "$w"; mkdir -p "$w"
  cp -R "$HERE/py/tabsplit/src" "$HERE/py/tabsplit/tests" "$HERE/py/tabsplit/pyproject.toml" "$w/"
  cp "$HERE/py/variants/$1" "$w/tests/test_settle.py"; shift
  for f in "$@"; do cp "$HERE/py/variants/$f" "$w/tests/"; done
  echo "--- variant: $name"
  (cd "$w" && mutmut run "tabsplit.settle*" >/dev/null 2>&1; python "$HERE/py/tally.py" | grep settle)
}
for v in no_tautology honest inputs_only spec; do
  variant "$v" "test_settle_$v.py"
  python "$HERE/py/diff_status.py" "$HERE/py/tabsplit" "$SCRATCH/py-$v" "tabsplit.settle*"
done
echo "--- inputs_only -> spec 多殺了哪些"
python "$HERE/py/diff_status.py" "$SCRATCH/py-inputs_only" "$SCRATCH/py-spec" "tabsplit.settle*"
echo "--- spec 之後還活著的"
(cd "$SCRATCH/py-spec" && mutmut results 2>&1 | grep survived)
for n in 5 12 29 58; do (cd "$SCRATCH/py-spec" && mutmut show "tabsplit.settle.x_settle__mutmut_$n" 2>&1 | grep -E '^(#|[-+] )'); done
echo "--- 倖存者分類（有界窮舉）"
python "$HERE/py/classify.py" "$SCRATCH/py-spec" 9 11 12 14 17 19 23 29 58
echo "--- variant: b5（多一組雙方同時歸零的輸入）"
w="$SCRATCH/py-b5"; rm -rf "$w"; mkdir -p "$w"
cp -R "$HERE/py/tabsplit/src" "$HERE/py/tabsplit/tests" "$HERE/py/tabsplit/pyproject.toml" "$w/"
cp "$HERE/py/variants/test_settle_spec.py" "$w/tests/test_settle.py"
cp "$HERE/py/variants/test_settle_b5.py" "$w/tests/"
(cd "$w" && mutmut run "tabsplit.settle*" 2>&1 | grep -E '^(AssertionError|FAILED|[0-9]+ failed|failed to)'; echo "[exit=${PIPESTATUS[0]}]")

section "3. Stryker：TypeScript 版 allocate（修好 B1）"
cd "$HERE/ts"
STRYKER="$AV_ROOT/lab/node_modules/.bin/stryker"
for cfg in weak strong; do
  echo "--- stryker run stryker.$cfg.json"
  "$STRYKER" run "stryker.$cfg.json" 2>&1 | grep -E '^(All files|File  |-+\||\s+\|)'
  node summarize.mjs "reports/$cfg.json"
done
echo "--- 只突變第 10–14 行（模擬只看 diff）"
# Stryker 的 INFO 行帶 ANSI 色碼、時間與 PID：先剝掉，輸出才能和章節逐字比對
clean() { sed -E -e 's/\x1b\[[0-9;]*m//g' -e 's/^[0-9:]+ \([0-9]+\) //'; }
"$STRYKER" run stryker.weak.json --mutate "allocate.ts:10-14" 2>&1 | clean | grep -E 'Instrumented|^All files'
echo "--- incremental：第二次執行重用上一次的結果"
"$STRYKER" run stryker.weak.json --incremental --incrementalFile reports/inc.json 2>&1 | clean | grep -E 'incremental|Done in'
"$STRYKER" run stryker.weak.json --incremental --incrementalFile reports/inc.json 2>&1 | clean | grep -E 'incremental report|reused|Done in'
echo "--- 權重不等時零頭給誰（規格沒說）"
node -e 'import("./allocate.ts").then((m) => console.log(JSON.stringify(m.allocate(10, [1, 2]))))'
rm -rf reports .stryker-tmp node_modules   # 這裡的 node_modules 只有 vitest/vite 的快取（.vite、.vite-temp）

section "4. cargo-mutants：Rust 版 settle（修好 B5）"
cd "$HERE/rs"
cargo mutants --list
for mode in weak strong; do
  echo "--- cargo mutants ($mode)"
  feat=""; [ "$mode" = strong ] && feat="--features=strong"
  start=$SECONDS
  cargo mutants --no-times $feat -o "$SCRATCH/rs-$mode" 2>&1 | grep -E '^(MISSED|TIMEOUT|[0-9]+ mutants tested)'
  echo "wall: $((SECONDS - start)) s（每次可能不同）"
  python "$HERE/durations.py" cargo "$SCRATCH/rs-$mode/mutants.out"
done
echo "--- strong 之後還 MISSED 的：有界窮舉分類"
bash "$HERE/rs/classify.sh" "$SCRATCH/rs-strong/mutants.out"
echo "--- 踩雷：哪些測試程式碼會被突變（--Zmutate-file 只列出、不執行）"
cargo mutants --Zmutate-file pitfall/cfg_gate.rs
echo "--- cargo mutants --in-diff b5-fix.diff（弱測試）"
cat b5-fix.diff
cargo mutants --no-times --in-diff b5-fix.diff -v -o "$SCRATCH/rs-diff" 2>&1 | grep -E '^(caught|MISSED|TIMEOUT|[0-9]+ mutants tested)'
echo "--- 同一份弱測試跑在修之前的版本（else if）上"
old="$SCRATCH/rs-b5old"; rm -rf "$old"; mkdir -p "$old"
cp -R Cargo.toml src tests "$old/"
(cd "$old" && patch -s -R -p1 < "$HERE/rs/b5-fix.diff" && grep -n "else if" src/lib.rs \
  && cargo test -q 2>&1 | grep "test result" | head -1 \
  && cargo test -q --features strong 2>&1 | grep -E "panicked|^test result: FAILED" | sed -E 's/ \([0-9]+\)//')

[ "$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)" = "$REPO_HEAD" ] \
  || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
