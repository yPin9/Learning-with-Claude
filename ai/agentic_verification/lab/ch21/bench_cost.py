"""契約的執行期成本。用法：PYTHONPATH=<ic|dl> python [-O] bench_cost.py

只量「契約通過」的路徑（輸入不會觸發 B1）：違反時的成本是產生錯誤訊息，不是常態。
每個數字 = 交錯量測 15 輪、每輪 number 次，取最小值 / number，單位 µs／次呼叫。每次執行會不同。
"""

import platform
import sys
import timeit

from tabsplit.allocate import allocate
from tabsplit.money import Money

# icontract 與 deal 都用 functools.wraps，原函式掛在 __wrapped__；
# icontract 在 -O 下根本不包裝（decorator 直接回傳原函式），所以沒有 __wrapped__
raw = getattr(allocate, "__wrapped__", allocate)


def fair(weights: list[int], result: list[Money]) -> bool:
    groups: dict[int, list[int]] = {}
    for w, m in zip(weights, result):
        groups.setdefault(w, []).append(m.minor)
    return all(max(g) - min(g) <= 1 for g in groups.values())


def with_assert(total: Money, weights: list[int]) -> list[Money]:
    result = raw(total, weights)
    assert sum(m.minor for m in result) == total.minor
    assert fair(weights, result)
    return result


def per_call_all(fs: dict, total: Money, weights: list[int], number: int, rounds: int = 15) -> dict:
    """三個版本交錯量測（每輪各跑 number 次），各取 rounds 輪中的最小值，降低背景負載的干擾。"""
    best = {k: float("inf") for k in fs}
    for _ in range(rounds):
        for k, f in fs.items():
            t = timeit.timeit(lambda: f(total, weights), number=number)
            best[k] = min(best[k], t)
    return {k: v / number * 1e6 for k, v in best.items()}


which = allocate.__module__ + " @ " + sys.modules["tabsplit"].__file__.split("ch21/")[-1].split("/")[0]
print(f"{which}  python {platform.python_version()} {platform.machine()}  __debug__={__debug__}")
for n, total, number in ((3, Money(900, "USD"), 5000), (50, Money(5000, "USD"), 500)):
    weights = [1] * n
    r = per_call_all({"raw": raw, "assert": with_assert, "contract": allocate}, total, weights, number)
    print(f"  n={n:2}  無檢查 {r['raw']:6.2f} µs   assert {r['assert']:6.2f} µs ({r['assert'] / r['raw']:.1f}x)"
          f"   契約 {r['contract']:6.2f} µs ({r['contract'] / r['raw']:.1f}x)")
