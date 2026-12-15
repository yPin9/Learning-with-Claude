"""印出契約違反的完整訊息（路徑縮成 lab/ 之後的部分）。用法：PYTHONPATH=<ic|dl> python show_messages.py"""

import os

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")) + os.sep
for call in (lambda: allocate(Money(1001, "USD"), [1, 1, 1]),
             lambda: settle({"a": 100, "b": -100, "c": 50, "d": -50})):
    try:
        call()
    except AssertionError as e:  # icontract 與 deal 的違反都是 AssertionError 的子類別
        print(f"{type(e).__module__}.{type(e).__name__}  (AssertionError 子類別: {isinstance(e, AssertionError)})")
        print(str(e).replace(ROOT, "lab/"))
        print("---")
