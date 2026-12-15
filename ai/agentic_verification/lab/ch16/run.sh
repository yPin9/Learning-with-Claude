#!/usr/bin/env bash
# Ch 16 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch16/run.sh
# tabsplit 一律複製到 mktemp 暫存資料夾再改（fixes.py 產生各種變體），不動 lab/tabsplit/；結束時刪掉。
# 不會呼叫 claude：agent 產的 property 檔已凍結在 lab/runs/ch16/，這裡只拿它們來跑。
# Hypothesis 設成 derandomize=True、不寫反例資料庫（props/conftest.py），所以反例每次相同。
# 全部跑完約 9 分鐘（第 5 段要把 10 個 agent 檔各跑在 16 個變體上）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1        # 不在 lab/ch16 留下 __pycache__
cd "$HERE"
W="$(mktemp -d)"
trap 'rm -rf "$W"' EXIT
TS="$AV_ROOT/lab/tabsplit"
section() { printf '\n######## %s\n' "$1"; }

section "0. 版本"
python --version; python -m pytest --version; python -c "import hypothesis; print('hypothesis', hypothesis.__version__)"

section "1. 修法本身先驗證：原版有症狀、全修好的版本沒有、只留 Bk 的版本有"
python fixes.py "$TS" "$W/check"

section "2. 本章的 property 跑在原版 tabsplit 副本上：反例"
python -c "import sys,pathlib; sys.path.insert(0,'.'); from fixes import make_variant, BUGS; make_variant(pathlib.Path('$TS'), pathlib.Path('$W/orig'), set(BUGS)); make_variant(pathlib.Path('$TS'), pathlib.Path('$W/fixed'), set())"
python falsify.py "$W/orig" props/test_spec_props.py

section "2b. 正文引用的幾個值（原版副本），以及修好的版本跑原本的 10 個範例測試"
PYTHONPATH="$W/orig/src" python - <<'PY'
from decimal import Decimal
from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import Money, parse_amount
from tabsplit.parse import parse_line
print("allocate(-1, [1,1,1])           ", [s.minor for s in allocate(Money(-1, "EUR"), [1, 1, 1])])
print("allocate(1 / 2, [0,1,1])        ", [s.minor for s in allocate(Money(1, "EUR"), [0, 1, 1])],
      [s.minor for s in allocate(Money(2, "EUR"), [0, 1, 1])])
print("parse_amount('0.1', 'JPY')      ", parse_amount("0.1", "JPY"))
print("14 EUR->JPY @3.5715 精確值 / 原版", Decimal(14) * Decimal("3.5715") / 100, "/", convert(Money(14, "EUR"), "JPY", Decimal("3.5715")))
print("60 JPY @0.0001 -> EUR / KWD     ", convert(Money(60, "JPY"), "EUR", Decimal("0.0001")), "/",
      convert(Money(60, "JPY"), "KWD", Decimal("0.0001")))
print("parse_line('a paid 0 JPY')      ", parse_line("a paid 0 JPY").weights)
try:
    parse_line("a paid Infinity USD for a")
except Exception as e:
    print("parse_line('a paid Infinity USD for a')", type(e).__name__)
PY
(cd "$W/fixed" && python -m pytest -q -p no:cacheprovider tests | tail -1)

section "3. 全修好的版本上，蛻變關係「總額 +1 沒人少付」仍然失敗"
python falsify.py "$W/fixed" props/test_spec_props.py -k monotone
echo '$ allocate(3) vs allocate(4)，權重 [1, 1, 4, 4]，全修好的版本（最大餘數法）'
PYTHONPATH="$W/fixed/src" python -c 'from tabsplit.allocate import allocate; from tabsplit.money import Money
for t in (3, 4): print(t, [s.minor for s in allocate(Money(t, "USD"), [1, 1, 4, 4])])'

section "4. 哪個 property 抓到哪個 bug（本章的 property）"
python matrix.py "$TS" "$W/m1" props/test_spec_props.py

section "4b. 換 20 個 seed：每一對 (property, bug) 抓到幾次"
python rate.py "$TS" "$W/rate"

section "5. 同一張表，換成 agent 從規格產的 property（凍結檔，lab/runs/ch16/）"
python matrix.py "$TS" "$W/m2" "$AV_ROOT"/lab/runs/ch16/test_*.py
