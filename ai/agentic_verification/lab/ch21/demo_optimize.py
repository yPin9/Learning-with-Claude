"""同一個 B1 輸入，五種檢查寫法，分別在 python 與 python -O 下跑。

用法：PYTHONPATH=../tabsplit/src python [-O] demo_optimize.py
只 import 凍結的原版 allocate（不修改它），在外面包上不同的檢查。
"""

import warnings

import deal
import icontract

from tabsplit.allocate import allocate
from tabsplit.money import Money


def fair(weights: list[int], result: list[Money]) -> bool:
    groups: dict[int, list[int]] = {}
    for w, m in zip(weights, result):
        groups.setdefault(w, []).append(m.minor)
    return all(max(g) - min(g) <= 1 for g in groups.values())


def with_assert(total: Money, weights: list[int]) -> list[Money]:
    result = allocate(total, weights)
    assert fair(weights, result), "同權重最多差 1"
    return result


# icontract 會讀原始碼來產生錯誤訊息，lambda 契約必須寫成 @decorator 形式（見 pitfalls.py）
@icontract.ensure(lambda weights, result: fair(weights, result))
def ic_default(total: Money, weights: list[int]) -> list[Money]:
    return allocate(total, weights)


@icontract.ensure(lambda weights, result: fair(weights, result), enabled=True)
def ic_forced(total: Money, weights: list[int]) -> list[Money]:
    return allocate(total, weights)


@deal.ensure(lambda total, weights, result: fair(weights, result))
def dl_default(total: Money, weights: list[int]) -> list[Money]:
    return allocate(total, weights)


dl_forced = dl_default  # 同一個函式；差別只在呼叫前有沒有 deal.enable()


def run(label: str, f) -> None:
    try:
        out = f(Money(1001, "USD"), [1, 1, 1])
        print(f"  回傳 {str([m.minor for m in out]):18} B1 溜過去   ← {label}")
    except AssertionError as e:
        print(f"  擋下 {type(e).__name__:29} ← {label}")


print(f"__debug__ = {__debug__}")
run("plain assert", with_assert)
run("icontract（預設 enabled=__debug__）", ic_default)
run("icontract（enabled=True）", ic_forced)
run("deal（預設）", dl_default)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    deal.enable()  # 在 -O 下 deal 會發 RuntimeWarning 提醒你
for w in caught:
    print(f"  [warning] {w.category.__name__}: {w.message}")
run("deal（呼叫 deal.enable() 之後）", dl_forced)
