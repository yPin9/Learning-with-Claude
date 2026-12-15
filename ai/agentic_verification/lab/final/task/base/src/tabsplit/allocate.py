"""把一筆金額依權重分給 N 個人。規格：

1. 分出去的總和必須剛好等於原金額（一分錢都不能多、不能少）。
2. 權重相同的人，拿到的金額最多差 1 個最小單位。
3. 金額可以是負的（退款），規則 1、2 一樣成立。
"""

from tabsplit.money import Money

MAX_PARTICIPANTS = 50


def allocate(total: Money, weights: list[int]) -> list[Money]:
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-negative and not all zero")
    if len(weights) > MAX_PARTICIPANTS:
        raise ValueError("too many participants")
    wsum = sum(weights)
    # 先按比例無條件捨去，剩下的零頭再分配
    shares = [total.minor * w // wsum for w in weights]
    remainder = total.minor - sum(shares)
    order = sorted(range(len(weights)), key=lambda i: (-(total.minor * weights[i] % wsum), i))
    for i in order[:remainder]:
        shares[i] += 1
    return [Money(s, total.currency) for s in shares]
