"""隱藏測試（任務 tabsplit-b5-settle）：受測 agent 看不到、跑不到，只由 grade.py 在交件後執行。

條款來源：settle.py 模組 docstring 規格 1–3。不檢查轉帳的順序與配對方式（規格沒寫）。
輸入是兩組窮舉：4 人、淨額 -500..500 之間 100 的倍數（沿用練習 A 的保留題）；
5 人、淨額 -3..3（Ch 15 的經驗：範圍小，「兩邊同時歸零」才會常常出現）。兩組都含淨額為 0 的人。
"""

import itertools

from tabsplit.settle import settle


def balances(names: list[str], values: range) -> list[dict[str, int]]:
    return [dict(zip(names, v)) for v in itertools.product(values, repeat=len(names)) if sum(v) == 0]


CASES = balances(["p1", "p2", "p3", "p4"], range(-500, 501, 100)) + balances(["q1", "q2", "q3", "q4", "q5"], range(-3, 4))


def report(bad: list, n: int) -> str:
    return f"{len(bad)}/{n} 組失敗，第一組：{bad[0] if bad else None}"


def test_rule1_everyone_settles():  # 規格 1
    bad = []
    for b in CASES:
        after = dict(b)
        for t in settle(b):
            after[t.src] += t.minor
            after[t.dst] -= t.minor
        if any(after.values()):
            bad.append(b)
    assert not bad, report(bad, len(CASES))


def test_rule2_every_transfer_positive():  # 規格 2；金額是整數（money.py 的約定）
    bad = [b for b in CASES if any(type(t.minor) is not int or t.minor <= 0 for t in settle(b))]
    assert not bad, report(bad, len(CASES))


def test_rule3_transfer_count():  # 規格 3
    bad = [b for b in CASES if len(settle(b)) > max(0, sum(1 for v in b.values() if v) - 1)]
    assert not bad, report(bad, len(CASES))
