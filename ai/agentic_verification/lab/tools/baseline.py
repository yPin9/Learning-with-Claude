"""確認 lab/tabsplit 仍是「凍結的原始狀態」：10 個測試全過，且 B1–B12 全部仍然存在。

用法：source lab/env.sh && python lab/tools/baseline.py
任何章節都不准修改 lab/tabsplit/；要修 bug、加設定、加測試，複製到 lab/chNN/ 再動手。
"""

import pathlib
import subprocess
import sys
from decimal import Decimal

ROOT = pathlib.Path(__file__).resolve().parents[1] / "tabsplit"
sys.path.insert(0, str(ROOT / "src"))

from tabsplit.allocate import allocate  # noqa: E402
from tabsplit.fx import convert  # noqa: E402
from tabsplit.money import Money, parse_amount  # noqa: E402
from tabsplit.parse import parse_line  # noqa: E402
from tabsplit.settle import settle  # noqa: E402

fails: list[str] = []


def check(name: str, cond: bool) -> None:
    print(f"{'ok ' if cond else 'FAIL'} {name}")
    if not cond:
        fails.append(name)


r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(ROOT / "tests")],
                   capture_output=True, text=True, cwd=ROOT)
check("10 example tests pass", "10 passed" in r.stdout)
check("B1 unfair allocation", [s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])] == [335, 333, 333])
check("B2 silent truncation", parse_amount("12.345", "USD") == Money(1234, "USD"))
check("B3 fx float/truncation", convert(Money(100, "USD"), "EUR", Decimal("0.29")) == Money(28, "EUR"))
check("B4 same-currency returns int", convert(Money(5, "USD"), "USD", Decimal(1)) == 5)
check("B5 zero transfer", any(t.minor == 0 for t in settle({"a": 100, "b": -100, "c": 50, "d": -50})))
check("B6 unstripped names", parse_line("alice paid 3 USD for alice, bob").weights == {"alice": 1, " bob": 1})
check("B7 missing for-clause", parse_line("alice paid 3 USD").weights == {"": 1})
try:
    parse_amount("Infinity", "USD")
    check("B8 OverflowError on Infinity", False)
except OverflowError:
    check("B8 OverflowError on Infinity", True)
check("B9 eval in api.py", "eval(" in (ROOT / "src/tabsplit/api.py").read_text())
check("B10 allocate imports api", "from tabsplit.api import" in (ROOT / "src/tabsplit/allocate.py").read_text())
check("B11 phantom dependency", "py-banker-rounding" in (ROOT / "pyproject.toml").read_text())
check("B12 tautological settle test", "len(transfers) == len(settle(balances))" in (ROOT / "tests/test_settle.py").read_text())
print("BASELINE OK" if not fails else f"BASELINE BROKEN: {fails}")
sys.exit(1 if fails else 0)
