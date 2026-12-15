"""把一筆金額依權重分給 N 個人。規格：

1. 分出去的總和必須剛好等於原金額（一分錢都不能多、不能少）。
2. 權重相同的人，拿到的金額最多差 1 個最小單位。
3. 金額可以是負的（退款），規則 1、2 一樣成立。

Ch 21：函式本體一字未改（B1 還在），只在上面加了 icontract 後置條件。
Ch 24：再加兩條 require（error=ValueError），讓 CrossHair 知道哪些輸入是合法的；函式本體的 raise 保留。
"""

import icontract

from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.money import Money


def _same_weight_within_one(weights: list[int], result: list[Money]) -> bool:
    """規格 2：把結果依權重分組，每組最大和最小差不超過 1。O(n)。"""
    groups: dict[int, list[int]] = {}
    for w, m in zip(weights, result):
        groups.setdefault(w, []).append(m.minor)
    return all(max(g) - min(g) <= 1 for g in groups.values())


@icontract.require(lambda weights: 1 <= len(weights) <= MAX_PARTICIPANTS, "人數 1..50", error=ValueError)
@icontract.require(lambda weights: all(w >= 0 for w in weights) and sum(weights) > 0, "權重非負且不全為 0", error=ValueError)
@icontract.ensure(lambda weights, result: len(result) == len(weights), "每個權重對應一份")
@icontract.ensure(lambda total, result: all(m.currency == total.currency for m in result), "幣別不變")
@icontract.ensure(lambda total, result: sum(m.minor for m in result) == total.minor, "規格 1：總和守恆")
@icontract.ensure(lambda weights, result: _same_weight_within_one(weights, result), "規格 2：同權重最多差 1")
def allocate(total: Money, weights: list[int]) -> list[Money]:
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-negative and not all zero")
    if len(weights) > MAX_PARTICIPANTS:
        raise ValueError("too many participants")
    wsum = sum(weights)
    # 先按比例無條件捨去，剩下的零頭再分配
    shares = [total.minor * w // wsum for w in weights]
    remainder = total.minor - sum(shares)
    shares[0] += remainder
    return [Money(s, total.currency) for s in shares]
