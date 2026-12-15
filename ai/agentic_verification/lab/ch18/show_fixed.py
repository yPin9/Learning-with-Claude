"""在某份 tabsplit 副本上印三個關鍵輸入的結果：allocate(-1000, [1,1,1])、一組會雙方同時歸零的 settle、
allocate(1, [0,1,1])（權重 0 的人排第一個）。

用法：python show_fixed.py <副本目錄> <標籤>
"""

import sys

sys.path.insert(0, f"{sys.argv[1]}/src")
from tabsplit.allocate import allocate  # noqa: E402
from tabsplit.money import Money  # noqa: E402
from tabsplit.settle import settle  # noqa: E402

shares = [s.minor for s in allocate(Money(-1000, "USD"), [1, 1, 1])]
transfers = [(t.src, t.dst, t.minor) for t in settle({"alice": 1, "bob": -1, "carol": 5, "dave": -5})]
zero_first = [s.minor for s in allocate(Money(1, "USD"), [0, 1, 1])]
print(f"{sys.argv[2]:<8} allocate(-1000,[1,1,1]) = {shares}   settle = {transfers}")
print(f"{sys.argv[2]:<8} allocate(1,[0,1,1]) = {zero_first}")
