"""Ch 2：verification 全過，validation 卻可能不過。

三個室友一年 365 筆共同開銷，每筆都用「符合 allocate docstring 規格」的實作分攤。
每一筆都通過規格（verification），但整本帳累積下來公不公平，是規格沒有回答的問題（validation）。
"""

import random
from fractions import Fraction

PEOPLE = ["alice", "bob", "carol"]          # 名單順序固定（例如照字母排序後存進資料庫）


def split_first(total: int, n: int, day: int) -> list[int]:
    """符合規格：零頭從名單第一個人開始給（等同 oracles.py 的 ref_first，同權重版本）。"""
    base, rem = divmod(total, n)
    return [base + (1 if i < rem else 0) for i in range(n)]


def split_rotate(total: int, n: int, day: int) -> list[int]:
    """也符合規格：零頭的起點每筆往後輪一個人。"""
    base, rem = divmod(total, n)
    return [base + (1 if (i - day) % n < rem else 0) for i in range(n)]


def ok_per_expense(total: int, shares: list[int]) -> bool:
    """docstring 規格第 1、2 條（三人同權重）：總和不變、最多差 1。"""
    return sum(shares) == total and max(shares) - min(shares) <= 1


rng = random.Random(2)                       # 固定 seed：每次跑出同一年的帳
amounts = [rng.randint(500, 5000) for _ in range(365)]   # 每筆 5.00 ~ 50.00 USD（以 cents 計）

for name, split in (("零頭從第一個人給", split_first), ("零頭輪流給", split_rotate)):
    paid = dict.fromkeys(PEOPLE, 0)
    passed = 0
    for day, total in enumerate(amounts):
        shares = split(total, len(PEOPLE), day)
        passed += ok_per_expense(total, shares)
        for p, s in zip(PEOPLE, shares):
            paid[p] += s
    fair = Fraction(sum(amounts), len(PEOPLE))   # 精確的三分之一，不捨入
    drift = {p: float(paid[p] - fair) for p in PEOPLE}
    print(f"{name}：365 筆中 {passed} 筆通過規格；一年下來每人比精確三分之一多付（cents）：",
          ", ".join(f"{p} {d:+.2f}" for p, d in drift.items()))
