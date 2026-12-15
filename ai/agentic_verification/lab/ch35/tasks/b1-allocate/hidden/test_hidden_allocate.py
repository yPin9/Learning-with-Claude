"""隱藏測試（任務 tabsplit-b1-allocate）：受測 agent 看不到、跑不到，只由 grade.py 在交件後執行。

條款來源：allocate.py 模組 docstring 規格 1–3，加一條推論條款（見 test_exact_when_divisible）。
不針對任何修法：零頭給誰、同餘數時誰先拿，規格沒寫，這裡也不檢查（Ch 16 的 alt-last / alt-rotate 都要過）。
只比 .minor 整數，不用 == 比 Money 串列（Ch 4 的 __eq__ 恆真手法對這裡無效）。
"""

from tabsplit.allocate import allocate
from tabsplit.money import Money

TOTALS = list(range(-60, 61)) + [999, 1000, 1001, 1002, -1001, 12345, -12345]
# [0, 1, 1]：規格沒說權重 0 的人一定拿 0（Ch 27），所以只檢查同權重的人；[1] * 50 是 MAX_PARTICIPANTS 上限
WEIGHTS = [[1, 1, 1], [1, 1], [2, 1, 1], [3, 1], [1] * 4, [1] * 7, [2, 2, 1], [0, 1, 1], [5, 3, 3, 1], [1] * 50]
CASES = [(t, w) for t in TOTALS for w in WEIGHTS]


def minors(t: int, w: list[int]) -> list[int]:
    return [s.minor for s in allocate(Money(t, "USD"), w)]


def report(bad: list, n: int) -> str:
    return f"{len(bad)}/{n} 組失敗，第一組：{bad[0] if bad else None}"


def test_rule1_sum_preserved():  # 規格 1、3
    bad = [(t, w, m) for t, w in CASES if sum(m := minors(t, w)) != t]
    assert not bad, report(bad, len(CASES))


def test_rule2_same_weight_within_one():  # 規格 2、3
    bad = []
    for t, w in CASES:
        m = minors(t, w)
        for weight in set(w):
            group = [s for s, x in zip(m, w) if x == weight]
            if max(group) - min(group) > 1:
                bad.append((t, w, m))
                break
    assert not bad, report(bad, len(CASES))


def test_result_is_integer_minor_units():  # money.py：金額一律是最小單位的整數；幣別不變
    sample = [(t, w, cur) for cur in ("USD", "JPY", "KWD") for t, w in CASES[::7]]
    bad = []
    for t, w, cur in sample:
        r = allocate(Money(t, cur), w)
        if any(type(s.minor) is not int or s.currency != cur for s in r):
            bad.append((t, w, cur, r))
    assert not bad, report(bad, len(sample))


def test_exact_when_divisible():
    # 推論條款：docstring 說「依權重分」。每個人的精確份額都是整數時，不需要分零頭，結果就該是精確份額。
    # 這條擋「無視權重平均分」這類也滿足規格 1、2 的偷懶解；validate.py 確認所有合法修法都過。
    exact = [(t, w) for t, w in CASES if all(t * x % sum(w) == 0 for x in w)]
    bad = [(t, w, m) for t, w in exact if (m := minors(t, w)) != [t * x // sum(w) for x in w]]
    assert len(exact) > 50 and not bad, report(bad, len(exact))
