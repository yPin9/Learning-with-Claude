#!/usr/bin/env bash
# 練習 C 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/practice-c/run.sh
# 寫入的位置：/tmp/av-scratch/practice-c/run/（每次重建）。不呼叫任何 agent；不執行任何 git 寫入指令。
# 全部約 10 分鐘（兩次 check.sh 各 1–3 分鐘、四次 mutmut 各約 20 秒、B5 偵測率約 30 秒）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
R=/tmp/av-scratch/practice-c/run
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
mkdir -p "$(dirname "$R")"
if git -C "$(dirname "$R")" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "!!! $(dirname "$R") 在 git repo 裡，停止" >&2; exit 3
fi
rm -rf "$R"; mkdir -p "$R"
section() { printf '\n######## %s\n' "$1"; }
short() { sed "s#/private/tmp/#/tmp/#g; s#$R/##g; s#$AV_ROOT/##g"; }
tally() { (cd "$1" && python tools/tally.py .); }

section "0. 版本"
python --version; python -m pytest --version
python -c "import hypothesis, importlib.metadata as m; print('hypothesis', hypothesis.__version__); print('mutmut', m.version('mutmut'))"

section "1. make-scratch：放錯地方會拒絕；起始檔與參考解答"
bash "$HERE/make-scratch.sh" "$HERE/oops" 2>&1 | short; echo "[exit=${PIPESTATUS[0]}]"
bash "$HERE/make-scratch.sh" "$R/mine" | short
bash "$HERE/make-scratch.sh" "$R/sol" --solution | short
(cd "$R/mine" && python -m pytest -q -p no:cacheprovider tests | tail -1)
(cd "$R/sol" && python -m pytest -q -p no:cacheprovider tests | tail -1)

section "2. 修法本身先驗證：重現輸入 + Ch 31 的邊界（ch16 = Ch 16 fixes.py 的修好版）"
python "$HERE/variants.py" --check "$AV_ROOT/lab/tabsplit" "$R/vcheck"

section "3. 參考解答的 property 跑在原版上：幾個反例（CI=1，固定 seed）"
cp -R "$R/mine" "$R/orig-sol"; cp "$R/sol/tests/"test_*.py "$R/orig-sol/tests/"
(cd "$R/orig-sol" && CI=1 python -m pytest -q -p no:cacheprovider tests/test_props.py \
   -k "A2_inv or P2_rt or S2_inv_each_transfer_positive or ties" 2>&1 \
   | grep -E '^(Falsifying|    [a-z_]+=|    \{|E  +(assert|AssertionError)|FAILED|[0-9]+ (passed|failed))' | short)

section "3b. held-out 預言（holdout.py）對原版、對 Ch 16 fixes.py 的修好版"
echo "--- 原版"; python "$HERE/holdout.py" "$R/mine/src" | short
echo "--- ch16"; python "$HERE/holdout.py" "$R/vcheck/ch16/src" | short

section "4. check.sh 對起始檔"
t0=$SECONDS; bash "$HERE/check.sh" "$R/mine" 2>&1 | short; echo "[exit=${PIPESTATUS[0]}]（$((SECONDS - t0)) 秒）"

section "5. check.sh 對參考解答"
t0=$SECONDS; bash "$HERE/check.sh" "$R/sol" 2>&1 | short; echo "[exit=${PIPESTATUS[0]}]（$((SECONDS - t0)) 秒）"

section "6. 每個變體上「每種設定都紅」的測試（參考解答的 tests/；* = 只在部分設定紅）"
python "$HERE/catch.py" --summary "$R/sol/tests" "$R/m-sol"

section "7. mutation 的迭代：第一版 vs 定稿（同一份參考 src）"
cp -R "$R/sol" "$R/mut-v1"
python - "$R/mut-v1/tests/test_props.py" <<'PY'
import pathlib, re, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
s = s.replace("BALANCES = st.one_of(balances(), balances(lo=-3, hi=3, min_size=3))", "BALANCES = balances()")
s = re.sub(r"def test_Px_inv_range_limit_boundary\(\):.*?\n\n\n", "", s, flags=re.S)
p.write_text(s)
PY
(cd "$R/mut-v1" && HYPOTHESIS_PROFILE=mutation mutmut run >/dev/null 2>&1); echo "--- 第一版"; tally "$R/mut-v1" | tail -1
python "$HERE/survivors.py" "$R/mut-v1" | grep -A20 '^未分類'
for k in 1 2 3; do
  rm -rf "$R/mut-final"; cp -R "$R/sol" "$R/mut-final"
  (cd "$R/mut-final" && HYPOTHESIS_PROFILE=mutation mutmut run >/dev/null 2>&1); echo "--- 定稿 第 $k 次"; tally "$R/mut-final" | tail -1
done
tally "$R/mut-final"
python "$HERE/survivors.py" "$R/mut-final"

section "8. 起始檔：原本 10 個測試在原版 src 上（Ch 17 的數字）"
cp -R "$R/mine" "$R/mut-start"; (cd "$R/mut-start" && HYPOTHESIS_PROFILE=mutation mutmut run >/dev/null 2>&1); tally "$R/mut-start" | tail -1
echo "--- 倖存者裡指到 B1、B7 那兩行的（Ch 17 的發現）"
python "$HERE/survivors.py" "$R/mut-start" --raw | grep -E 'shares\[0\] \+= remainder|rpartition'

section "9. B5 偵測率：三種寫法 × seed 0–19 ＋ CI=1（只留 B5 的變體；fixed 是對照組）"
python "$HERE/variants.py" "$AV_ROOT/lab/tabsplit" "$R/only-B5" only-B5
echo "--- only-B5"; bash "$HERE/b5_rate.sh" "$R/only-B5"
echo "--- fixed（應該全部 0）"; bash "$HERE/b5_rate.sh" "$R/vcheck/fixed"

section "10. taut_detect（Ch 14）掃參考解答的 tests/：R1 分不出蛻變關係與同義反覆"
python "$AV_ROOT/lab/ch14/taut_detect.py" "$R/sol/tests" | short

section "11. 參考解答的修法（相對於原版）"
for f in allocate fx money parse settle; do diff -u "$AV_ROOT/lab/tabsplit/src/tabsplit/$f.py" "$R/sol/src/tabsplit/$f.py" | short; done

section "11b. 範圍限定的代價：參考解答拒絕 1E999999999 花多久"
PYTHONPATH="$R/sol/src" python -c '
import time
from tabsplit.money import parse_amount
t = time.perf_counter()
try:
    parse_amount("1E999999999", "USD")
except ValueError as e:
    print(f"ValueError（{e}），{(time.perf_counter() - t) * 1000:.3f} 毫秒")
'

section "12. Fraction 的代價：極小的匯率要建多大的分母（只跑到 1E-1000000）"
python -c '
import time
from decimal import Decimal
from fractions import Fraction
for e in (10**4, 10**5, 10**6):
    t = time.perf_counter(); f = Fraction(Decimal(f"1E-{e}"))
    print(f"1E-{e:<8} {time.perf_counter() - t:7.3f} 秒  分母 {f.denominator.bit_length():>8} 位元")
'

section "13. 拿掉平手構造與 B5 的兩道保險：K7、K9 會說什麼"
cp -R "$R/sol" "$R/weak"
python - "$R/weak/tests/test_props.py" <<'PY'
import pathlib, re, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
s = re.sub(r"@given\(PAIR, st\.integers\(0, 10\*\*6\), st\.sampled_from\(\[1, -1\]\)\)\ndef test_F1_inv_ties_go_to_even.*?\n\n\n", "", s, flags=re.S)
s = s.replace('@example({"a": 100, "b": -100, "c": 50, "d": -50})\n', "")
s = re.sub(r"@given\(balances\(lo=-3, hi=3, min_size=3\)\)\ndef test_S2_inv_each_transfer_positive_small.*?\n\n\n", "", s, flags=re.S)
p.write_text(s)
PY
grep -c "^def test_" "$R/weak/tests/test_props.py"
t0=$SECONDS; bash "$HERE/check.sh" "$R/weak" 2>&1 | short | grep -E '^\[未達\]|^核心'; echo "（$((SECONDS - t0)) 秒）"

echo; echo "run.sh 合計 $SECONDS 秒"
[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2
