#!/usr/bin/env bash
# Ch 23 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch23/run.sh
#
# 決定性：
# - Hypothesis：固定 --hypothesis-seed=0，資料庫放 /tmp，每次相同（同一個 Hypothesis 版本下）。
# - CrossHair：搜尋順序有隨機成分，反例的具體數字每次可能不同；「Confirmed over all paths」與否應該穩定。
# - Kani、Dafny、Lean：結果固定；Kani 的反例數值與所有計時每次可能不同（機器上有其他工作時差到兩倍）。
# 很多段落是「故意失敗」的範例，所以不用 set -e。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
unset CI   # CI 變數會讓 Hypothesis 切到 ci profile
SCRATCH=/tmp/av-scratch/ch23
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"
export HYPOTHESIS_STORAGE_DIRECTORY="$SCRATCH/hyp"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE/py"

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s#$SCRATCH#\$SCRATCH#g" -e "s#$HERE/##g" -e "s#$AV_ROOT#\$AV_ROOT#g"; }

# 本腳本用到的 Dafny（內含 .NET）、Kani、Lean 都可能寫家目錄：開頭放記號，結尾檢查
bash "$AV_ROOT/lab/tools/home-diff.sh" mark >/dev/null

section "versions"
python -c "import hypothesis, crosshair; print('hypothesis', hypothesis.__version__, '/ crosshair-tool', crosshair.__version__)"
cargo kani --version 2>&1 | head -1; dafny --version; lean --version

section "1. Hypothesis（PBT）：tabsplit 的 allocate 與修正版"
(cd "$HERE/py" && python -m pytest -p no:cacheprovider -q --hypothesis-seed=0 alloc_props_test.py 2>&1 | clean)

section "2. CrossHair（符號執行 + SMT）：三個目標"
for f in sum_only sum_and_fair fixed_sum_and_fair; do
  echo "== $f"
  (cd "$HERE/py" && /usr/bin/time -p crosshair check --analysis_kind=PEP316 --per_condition_timeout=30 \
     --report_all "crosshair_alloc.$f" 2>&1 | clean)
done

section "3. Kani（bounded model checking）：3 個人、金額 i8"
cd "$HERE/rs"
/usr/bin/time -p cargo kani --harness b1_sum_and_fair --output-format terse \
  -Z concrete-playback --concrete-playback=print 2>&1 | sed -n '/Checking harness/,$p' | grep -v '^$' | clean
/usr/bin/time -p cargo kani --harness fixed_sum_and_fair --output-format terse 2>&1 \
  | sed -n '/Checking harness/,$p' | grep -v '^$' | clean

section "4. Dafny（演繹驗證）：B1 版，sum + Fair"
cd "$HERE/dfy"
dafny verify alloc_b1.dfy 2>&1
echo "-- 拿掉 Fair 那條 ensures，只證總和："
sed '/ensures Fair(w, a)/d' alloc_b1.dfy > "$SCRATCH/alloc_b1_sum_only.dfy"
dafny verify "$SCRATCH/alloc_b1_sum_only.dfy" 2>&1 | clean
echo "-- 修正版、沒寫 Sum/Fair 的迴圈不變式："
dafny verify alloc_fixed_noproof.dfy 2>&1

section "5. Lean 4（互動式證明）"
cd "$HERE/lean"
echo "-- Alloc.lean（修正版，三個等權重）"; lean Alloc.lean 2>&1; echo "exit=$?"
echo "-- AllocB1.lean（B1 版）"; lean AllocB1.lean 2>&1; echo "exit=$?"

section "6. 規格沒說的事：權重 0 的人拿到零頭（sum + Fair 都成立）"
(cd "$HERE/py" && python -c "
from tabsplit.allocate import allocate
from tabsplit.money import Money
print([m.minor for m in allocate(Money(1, 'USD'), [0, 1, 1])])")

section "home-diff"
bash "$AV_ROOT/lab/tools/home-diff.sh" check
