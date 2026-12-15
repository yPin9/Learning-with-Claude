"""用已知會觸發 bug 的輸入呼叫 tabsplit，印出結果或例外。

用法：PYTHONPATH=<ic|dl|../tabsplit/src> python demo_catch.py
同一支腳本跑三個版本：原版（沒有契約）、icontract 版、deal 版。
"""

from decimal import Decimal

import tabsplit
from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

CASES = [
    ("B1", "allocate(1001 USD, [1,1,1])", lambda: allocate(Money(1001, "USD"), [1, 1, 1])),
    ("B1", "allocate(-10 USD, [1,1,1])", lambda: allocate(Money(-10, "USD"), [1, 1, 1])),
    ("B2", 'parse_amount("12.345", "USD")', lambda: parse_amount("12.345", "USD")),
    ("B8", 'parse_amount("Infinity", "USD")', lambda: parse_amount("Infinity", "USD")),
    ("B8", 'parse_amount("sNaN", "USD")', lambda: parse_amount("sNaN", "USD")),
    ("B7", 'parse_line("alice paid 3 USD")', lambda: parse_line("alice paid 3 USD")),
    ("B6", 'parse_line("... for alice, bob")', lambda: parse_line("alice paid 3 USD for alice, bob")),
    ("B5", "settle(a:100 b:-100 c:50 d:-50)", lambda: settle({"a": 100, "b": -100, "c": 50, "d": -50})),
    ("B3", 'convert(100 USD -> EUR @0.29)', lambda: convert(Money(100, "USD"), "EUR", Decimal("0.29"))),
    ("B4", 'convert(5 USD -> USD @1)', lambda: convert(Money(5, "USD"), "USD", Decimal(1))),
]


def short(x: object) -> str:
    if isinstance(x, list):
        return "[" + ", ".join(getattr(i, "minor", None).__str__() if hasattr(i, "minor") else repr(i) for i in x) + "]"
    if hasattr(x, "weights"):
        return f"weights={x.weights}"
    return repr(x)


print("tabsplit from:", tabsplit.__file__.split("lab/")[-1])
for bug, label, call in CASES:
    try:
        out = call()
        print(f"{bug}  {label:36} -> 回傳 {short(out)}")
    except Exception as e:
        lines = str(e).splitlines() or [""]
        # icontract 的第一行是「File <路徑>, line N」，第二行才是條款描述
        first = lines[1] if lines[0].startswith("File ") and len(lines) > 1 else lines[0]
        print(f"{bug}  {label:36} -> {type(e).__name__}: {first[:60]}")
