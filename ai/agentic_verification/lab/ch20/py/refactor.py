"""舊版本當參考：一個號稱「純重構、行為不變」的 allocate，和 tabsplit 原版逐筆比對。

重構的規格就是「和舊版輸出完全相同」，所以這裡用 == 比對是對的（和 fx/split 那種「規格是關係」的情況不同）。
用法：python refactor.py   （Hypothesis 固定 seed 0）
"""

from hypothesis import given, seed, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate as old_allocate
from tabsplit.money import Money


def new_allocate(total: Money, weights: list[int]) -> list[Money]:
    """「整理過」的版本：抽出 helper、改用 divmod，順手把零頭交給權重最大的人（作者以為原版就是這樣）。"""
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-negative and not all zero")
    if len(weights) > 50:
        raise ValueError("too many participants")
    wsum = sum(weights)
    shares = [divmod(total.minor * w, wsum)[0] for w in weights]
    shares[weights.index(max(weights))] += total.minor - sum(shares)
    return [Money(s, total.currency) for s in shares]


@seed(0)
@settings(max_examples=500, database=None)
@given(st.integers(-10**6, 10**6), st.lists(st.integers(0, 5), min_size=1, max_size=6))
def same_as_old(total: int, weights: list[int]) -> None:
    try:
        old = old_allocate(Money(total, "USD"), weights)
    except ValueError:
        return  # 舊版拒絕的輸入：不在比對範圍（另外可以比「兩邊都拒絕」）
    assert new_allocate(Money(total, "USD"), weights) == old, (total, weights)


try:
    same_as_old()
    print("500 筆全部一致")
except AssertionError as e:
    total, weights = e.args[0]
    print(f"縮小後的反例：total={total}, weights={weights}")
    print("  舊版：", [m.minor for m in old_allocate(Money(total, "USD"), weights)])
    print("  新版：", [m.minor for m in new_allocate(Money(total, "USD"), weights)])
