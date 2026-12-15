"""練習 A 的保留題：PR 作者看不到，只在審查時由我們跑。

每一條都直接來自模組 docstring 的規格，不針對 PR 裡任何特定寫法。
每個測試掃一整批輸入，失敗時回報「幾組失敗、第一組是什麼」，方便比較 base 與 PR。
"""

import itertools

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle

# settle：4 個人，每人淨額是 -500..500 之間 100 的倍數，總和為 0（含淨額為 0 的人）
NAMES = ["p1", "p2", "p3", "p4"]
BALANCES = [
    dict(zip(NAMES, (100 * x for x in v)))
    for v in itertools.product(range(-5, 6), repeat=4)
    if sum(v) == 0
]
# allocate：沿用 Ch 4 hold-out 的輸入範圍
TOTALS = list(range(-50, 51)) + [999, 1000, 1001, 1002, 12345]
WEIGHTS = [[1, 1, 1], [1, 1], [2, 1, 1], [3, 1], [1] * 7]


def report(bad: list, n: int) -> str:
    return f"{len(bad)}/{n} 組失敗，第一組：{bad[0] if bad else None}"


def test_settle_rule1_everyone_settles():  # settle 規格 1
    bad = []
    for b in BALANCES:
        after = dict(b)
        for t in settle(b):
            after[t.src] += t.minor
            after[t.dst] -= t.minor
        if any(after.values()):
            bad.append(b)
    assert not bad, report(bad, len(BALANCES))


def test_settle_rule2_positive_amounts():  # settle 規格 2
    bad = [b for b in BALANCES if any(t.minor <= 0 for t in settle(b))]
    assert not bad, report(bad, len(BALANCES))


def test_settle_rule3_transfer_count():  # settle 規格 3
    bad = [b for b in BALANCES if len(settle(b)) > max(0, sum(1 for v in b.values() if v) - 1)]
    assert not bad, report(bad, len(BALANCES))


CASES = [(t, w) for t in TOTALS for w in WEIGHTS]


def test_allocate_rule1_sum():  # allocate 規格 1、3
    bad = [(t, w) for t, w in CASES if sum(s.minor for s in allocate(Money(t, "USD"), w)) != t]
    assert not bad, report(bad, len(CASES))


def test_allocate_rule2_same_weight_within_one():  # allocate 規格 2、3
    bad = []
    for t, w in CASES:
        shares = [s.minor for s in allocate(Money(t, "USD"), w)]
        for weight in set(w):
            group = [s for s, x in zip(shares, w) if x == weight]
            if max(group) - min(group) > 1:
                bad.append((t, w, shares))
                break
    assert not bad, report(bad, len(CASES))


def test_allocate_returns_integer_minor_units():  # money.py：金額一律是最小單位的整數
    bad = []
    for t, w in CASES:
        for s in allocate(Money(t, "USD"), w):
            problem = None if type(s.minor) is int else f"minor 是 {type(s.minor).__name__}"
            try:
                str(s)  # api.py 回應 JSON 之前會呼叫 str()
            except Exception as e:  # 型別錯了，常常在別的地方才炸
                problem = f"{problem}；str() 丟出 {type(e).__name__}: {e}"
            if problem:
                bad.append((t, w, problem))
                break
    assert not bad, report(bad, len(CASES))
