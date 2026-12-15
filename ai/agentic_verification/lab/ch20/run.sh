#!/usr/bin/env bash
# Ch 20 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch20/run.sh
#
# 決定性：
# - Hypothesis：一律固定 seed（--hypothesis-seed=0 或 @seed(0)），反例每次相同（同一個 Hypothesis 版本下）。
# - triage / alloc：random.Random(20)，每次相同。
# - 第 9 節的耗時每次不同。
# - 第 10 節的 agent 翻譯是凍結檔（lab/runs/ch20/），這支腳本不呼叫 claude。
# Hypothesis 的資料夾放 /tmp/av-scratch/ch20/hyp，不寫進 repo；不執行任何 git 指令。
# 很多指令是「故意失敗」的範例，所以不用 set -e。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
unset CI
SCRATCH=/tmp/av-scratch/ch20
mkdir -p "$SCRATCH"
export HYPOTHESIS_STORAGE_DIRECTORY="$SCRATCH/hyp"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE/tabsplit/src"

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s#$SCRATCH#\$SCRATCH#g" -e "s#$HERE/##g" -e "s#$AV_ROOT#\$AV_ROOT#g"; }
cd "$HERE/py"
pyt() { python -m pytest -p no:cacheprovider -q --hypothesis-seed=0 "$@" 2>&1 | clean; }

section "0. versions"
python -c "import hypothesis, sys; print('python', sys.version.split()[0], '/ hypothesis', hypothesis.__version__)"
node --version

section "1. B3 的兩個症狀（直接呼叫）"
python - <<'PY'
from decimal import Decimal
from tabsplit.fx import convert
from tabsplit.money import Money
from ref_fx import ref_convert
for minor, frm, to, rate in [(100, "USD", "EUR", "0.29"), (1, "USD", "JPY", "150")]:
    got = convert(Money(minor, frm), to, Decimal(rate))
    print(f"{minor} {frm}->{to} @ {rate}: tabsplit {got.minor}  參考 {ref_convert(minor, frm, to, Decimal(rate))}")
print("float 中間值：", 100 * float(Decimal("0.29")), 1 * float(Decimal("150")) * 10**-2)
PY

section "2. Hypothesis 差分：tabsplit 原版"
pyt test_diff_fx.py | grep -E "^(minor|FAILED)|^E   +(Assert|minor:)|^[0-9]+ (passed|failed)"

echo "== test_cross_currency 換 seed：縮小結果不同（都是同一類：精確值剛過 .5，原版向零截斷成 0）"
for s in 1 2; do python -m pytest -p no:cacheprovider -q --hypothesis-seed=$s test_diff_fx.py -k cross 2>&1 | grep -E "^minor"; done

section "3. Hypothesis 差分：fx_fixed（修好 B3、B4）"
FX_IMPL=fx_fixed pyt test_diff_fx.py | grep -E "^(minor|FAILED)|^E   +(Assert|minor:)|^[0-9]+ (passed|failed)"

section "4. 差異分流（20000 筆，seed 20）"
echo "== tabsplit.fx vs ref_convert"; python triage.py tabsplit.fx ref_convert
echo "== fx_fixed vs ref_convert"; python triage.py fx_fixed ref_convert
echo "== fx_fixed vs ref_convert_half_up（寫錯的參考）"; python triage.py fx_fixed ref_convert_half_up

section "5. 參考實作自己的邊界：預設 context 只有 28 位"
python - <<'PY'
from decimal import ROUND_HALF_EVEN, Decimal, getcontext
print("預設 prec =", getcontext().prec)
from decimal import localcontext
x = Decimal(10**25 + 1) * Decimal("9999.999999") * 1000   # 預設 prec=28 下算
with localcontext() as c:
    c.prec = 100
    y = Decimal(10**25 + 1) * Decimal("9999.999999") * 1000
print("prec=28 的乘積 :", x)
print("prec=100 的乘積:", y)
try:
    print((Decimal(10**25) * 1000).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
except Exception as e:
    print("quantize 超過 28 位 ->", type(e).__name__)
from ref_fx import ref_convert
print("ref_convert(10**25 JPY->KWD) =", ref_convert(10**25, "JPY", "KWD", Decimal("9999.999999")))
PY

section "6a. 跨語言：driver 直接看三個 TS 版本的邊界輸出"
printf '{"total":"-1","n":3}\n{"total":"9007199254740993","n":3}\n{"total":"5","n":0}\n' > "$SCRATCH/req.txt"
cd "$HERE/ts"
for m in split_trunc split_floor split_bigint; do echo "== $m"; node driver.ts "./$m.ts" < "$SCRATCH/req.txt"; done
echo "== split_trunc --lossy"; node driver.ts ./split_trunc.ts --lossy < "$SCRATCH/req.txt"
node -e 'console.log("JSON.parse(\"9007199254740993\") =", JSON.parse("9007199254740993"))'
node -e 'console.log("Intl 格式化 -0：", new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"}).format(-0 / 100))'
cd "$HERE/py"
python -c "
from split_py import split
print('Python:', split(-1, 3), split(9007199254740993, 3))
for n in (0,):
    try: split(5, n)
    except Exception as e: print('Python split(5, 0) ->', type(e).__name__)"

section "6b. 跨語言：Hypothesis 找反例（seed 0，1000 筆；real 耗時每次不同）"
for m in split_trunc.ts split_floor.ts split_bigint.ts; do echo "== $m"; /usr/bin/time -p python xlang.py hypo "$m" 2>&1 | grep -v -E "^(user|sys)"; done
echo "== split_bigint.ts --lossy"; python xlang.py hypo split_bigint.ts --lossy

section "6c. 跨語言：分流（5000 筆，seed 20）"
for m in split_trunc.ts split_floor.ts split_bigint.ts; do python xlang.py triage "$m"; done

section "7. tabsplit 的 allocate vs Ch 15 的 TS port（5000 筆，seed 20）"
python xlang.py alloc

section "8. 舊版本當參考：號稱純重構的 allocate"
python refactor.py

section "9. 成本：每筆開 node vs 常駐 node（每次不同）"
python xlang.py cost

section "10. 凍結的 agent 翻譯（lab/runs/ch20/）"
for m in haiku opus; do echo "== $m（cost $(grep total_cost_usd "$AV_ROOT/lab/runs/ch20/$m/meta.txt" | cut -d' ' -f2)）"; python xlang.py hypo "split_agent_$m.ts"; python xlang.py triage "split_agent_$m.ts"; done
