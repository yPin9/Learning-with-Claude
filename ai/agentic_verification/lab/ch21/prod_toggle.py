"""生產環境的三檔開關：便宜的必開（fail-closed）、貴的靠環境變數、可疑的只記錄（fail-open + 抽樣）。

用法：PYTHONPATH=../tabsplit/src [ICONTRACT_SLOW=1] [SHADOW_RATE=1.0] python [-O] prod_toggle.py
"""

import functools
import logging
import os
import random

import icontract

from tabsplit.allocate import allocate
from tabsplit.money import Money

logging.basicConfig(format="%(levelname)s %(message)s")
log = logging.getLogger("contracts")
RATE = float(os.environ.get("SHADOW_RATE", "0"))
violations = {"shadow": 0}


def shadow(pred, name: str):
    """fail-open：抽樣檢查、違反只記 log 與計數，照常回傳。給『錯了也不能讓請求失敗』的地方用。"""
    def deco(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            result = f(*args, **kwargs)
            if RATE and random.random() < RATE and not pred(*args, result=result, **kwargs):
                violations["shadow"] += 1
                log.warning("contract %s violated: args=%r result=%r", name, args, result)
            return result
        return wrapper
    return deco


def fair(weights: list[int], result: list[Money]) -> bool:
    groups: dict[int, list[int]] = {}
    for w, m in zip(weights, result):
        groups.setdefault(w, []).append(m.minor)
    return all(max(g) - min(g) <= 1 for g in groups.values())


# 第 1 檔：總和守恆。O(n)、錯了就是錢不見 → 生產環境也開，-O 也不關（enabled=True），違反就擋（fail-closed）
@icontract.ensure(lambda total, result: sum(m.minor for m in result) == total.minor, "總和守恆", enabled=True)
# 第 2 檔：公平性。假設它很貴 → 只在 ICONTRACT_SLOW 有設定、且不是 -O 時檢查
@icontract.ensure(lambda weights, result: fair(weights, result), "同權重最多差 1（SLOW）", enabled=icontract.SLOW)
# 第 3 檔：同一條公平性，但用 fail-open 的影子模式抽樣記錄
@shadow(lambda total, weights, result: fair(weights, result), "fairness(shadow)")
def split(total: Money, weights: list[int]) -> list[Money]:
    return allocate(total, weights)


print(f"__debug__={__debug__} ICONTRACT_SLOW={os.environ.get('ICONTRACT_SLOW', '')!r} SHADOW_RATE={RATE}")
try:
    out = split(Money(1001, "USD"), [1, 1, 1])
    print("  回傳", [m.minor for m in out], "| shadow 違反次數:", violations["shadow"])
except icontract.ViolationError as e:
    print("  擋下:", str(e).splitlines()[1])
