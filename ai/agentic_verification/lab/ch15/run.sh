#!/usr/bin/env bash
# Ch 15 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch15/run.sh
#
# 決定性：
# - Hypothesis：有固定 seed（--hypothesis-seed / @seed / CI profile 的 derandomize）的段落每次相同；
#   第 4 節的「反例資料庫」故意不固定 seed，第一次的「第一個反例」每次不同，縮小後的結果與第二次的重播相同。
# - fast-check：全部指定 seed，每次相同。
# - proptest：全部用 PROPTEST_RNG_SEED 固定，每次相同（同一個 proptest 版本下）。
# - 時間（秒數）每次不同。
# Hypothesis 的資料庫與常數快取一律放 /tmp/av-scratch/ch15/hyp，不寫進 repo。
# 很多指令是「故意失敗」的範例，所以不用 set -e。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
unset CI   # CI 變數會讓 Hypothesis 自動切到 ci profile；只在第 5 節明確打開
SCRATCH=/tmp/av-scratch/ch15
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"
export HYPOTHESIS_STORAGE_DIRECTORY="$SCRATCH/hyp"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE/tabsplit/src"
BIN="$AV_ROOT/lab/node_modules/.bin"

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s#$SCRATCH#\$SCRATCH#g" -e "s#$HERE/##g" -e "s#$AV_ROOT#\$AV_ROOT#g"; }
pyt() { (cd "$HERE/py" && python -m pytest -p no:cacheprovider "$@" 2>&1 | clean); }

section "versions"
python -c "import hypothesis; print('hypothesis', hypothesis.__version__)"
node -e "console.log('fast-check', require('$AV_ROOT/lab/node_modules/fast-check/package.json').version)"
"$BIN/vitest" --version; "$BIN/tsc" --version; cargo --version
grep -A1 'name = "proptest"' "$HERE/rs/Cargo.lock" 2>/dev/null | tail -1

section "1. Hypothesis：五個 property，固定 seed 0"
pyt test_props.py -q --hypothesis-seed=0

section "2. 統計：產生、過濾、縮小各花多少"
pyt test_props.py -q --hypothesis-seed=0 --hypothesis-show-statistics -k "equal_weights or total" | sed -n '/Hypothesis Statistics/,$p'

section "3. 第一個反例 vs 縮小後（固定 seed，不用資料庫）"
cd "$HERE/py"
for s in 0 1 2 3; do echo "== seed $s"; python trace_shrink.py seed "$s"; done
echo "== seed 1 再跑一次"; python trace_shrink.py seed 1
echo "== seed 0..29"; python trace_shrink.py many 30

section "4. 反例資料庫：同一個資料庫跑兩次（不固定 seed，第一次的起點每次不同）"
echo "== 第 1 次"; python trace_shrink.py db "$SCRATCH/db"
echo "== 第 2 次"; python trace_shrink.py db "$SCRATCH/db"
echo "== 資料庫內容"
(cd "$SCRATCH/db" && for d in */; do echo "$d $(ls "$d" | wc -l | tr -d ' ') 個檔案"; done)
python - "$SCRATCH/db" <<'EOF'
import pathlib, sys
from hypothesis.database import choices_from_bytes  # 內部函式，版本間可能改變
root = pathlib.Path(sys.argv[1])
for d in sorted(root.iterdir()):
    files = list(d.iterdir())
    if len(files) == 1:  # 主語料庫：每個 bug 一筆、已縮小
        print(d.name, "->", choices_from_bytes(files[0].read_bytes()))
EOF

section "5. CI profile（CI=1）：derandomize、不用資料庫、印 reproduce_failure"
rm -rf "$SCRATCH/hyp/patches"   # 只看這一節寫出的 patch
for i in 1 2; do
  echo "== 第 $i 次"
  (cd "$HERE/py" && CI=1 python -m pytest -p no:cacheprovider test_props.py -q 2>&1 | grep -E "reproduce_failure|passed|failed" | sort -u | clean)
done
echo "== Hypothesis 寫出的 patch（$(ls "$SCRATCH/hyp/patches" | wc -l | tr -d ' ') 個；印最新的一個，Date 那行每次不同）"
cat "$(ls -t "$SCRATCH"/hyp/patches/* | head -1)" | clean

section "6. 偵測率：同一個 property，seed 0..49，各自 max_examples=100"
echo "== rate_test.py（檔名像測試檔，Hypothesis 不收集它的常數）"
python rate_test.py 50
echo "== 同一份程式改名成 rate.py（它的常數 ±1000、±1000000 會進常數池）"
cp rate_test.py "$SCRATCH/rate.py" && python "$SCRATCH/rate.py" 50

section "7. 踩雷：產生器太窄、filter 太嚴"
pyt test_pitfalls.py -q --hypothesis-seed=0 --hypothesis-show-statistics | sed -n '/Hypothesis Statistics/,$p'

echo "== filter 版產生器實際產生了什麼（seed 0、不用資料庫）"
python - <<'PYEOF'
from hypothesis import given, seed, settings, strategies as st
s = st.dictionaries(st.text(min_size=1, max_size=3), st.integers(-1000, 1000), min_size=2).filter(
    lambda b: sum(b.values()) == 0)
seen = []
seed(0)(settings(database=None)(given(s)(lambda b: seen.append(b))))()
print(f"有效輸入 {len(seen)} 個，其中含非零淨額的 {sum(1 for b in seen if any(b.values()))} 個")
PYEOF

section "8. 對照組：依型別縮小的天真 shrinker"
python naive_shrink.py

section "9. 順手一試：parse_amount 只准丟 ValueError（兩種產生器）"
pyt test_b8_probe.py -q --hypothesis-seed=0 | grep -E "distinct failures|^ *\| [a-zA-Z.]*(Error|Operation)|d=|passed|failed"

section "10. fast-check（TypeScript port）"
cd "$HERE/ts"
echo "\$ tsc --noEmit ..."; "$BIN/tsc" --noEmit --strict --allowImportingTsExtensions --module nodenext --target es2023 --types node allocate.ts props.ts many.ts local_min.ts; echo "[exit=$?]"
echo "\$ node props.ts 42"; node props.ts 42
echo "\$ node props.ts 7"; node props.ts 7
echo "\$ node props.ts 42 <path>（重播）"
node props.ts 42 "4:1:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:3:1:4:1:2:9:10:7:8:7:10:9:9:7:8:8:1" | tail -1
echo "\$ node many.ts 30"; node many.ts 30
echo "\$ node local_min.ts"; node local_min.ts
echo "\$ vitest run allocate.test.ts"
"$BIN/vitest" run --root . allocate.test.ts 2>&1 | clean | sed -n '1,14p;/Test Files/,/Tests /p'
rm -rf "$HERE/ts/node_modules"   # vitest 的快取

section "11. proptest（Rust port）"
cd "$HERE/rs"
rm -rf proptest-regressions
cargo build --tests -q 2>&1 | tail -3
for i in 1 2; do
  echo "== PROPTEST_RNG_SEED=3，第 $i 次"
  PROPTEST_RNG_SEED=3 cargo test -q 2>&1 | grep -vE "^\s*$|RUST_BACKTRACE|^running|^error: test failed" | clean
done
echo "== proptest-regressions/lib.txt"; grep -v '^#' proptest-regressions/lib.txt
rm -rf proptest-regressions
echo "== PROPTEST_RNG_SEED=1..20 的縮小結果（不存檔）"
for s in $(seq 1 20); do
  PROPTEST_DISABLE_FAILURE_PERSISTENCE=1 PROPTEST_RNG_SEED=$s cargo test -q equal_weights 2>&1 \
    | awk '/minimal failing input/{f=1} f{printf "%s", $0} /successes/{exit}' \
    | sed -E 's/.*input: *//; s/[[:space:]]+successes.*//; s/[[:space:]]+//g; s/,\]/]/'
  echo
done | sort | uniq -c | sort -rn
