"""Ch 41：一個「非決定性、但抓的是真 bug」的測試。

settle 規格 2：每筆轉帳金額都大於 0（B5 會產生 0 元轉帳）。產生器和 Ch 15 test_props.py 相同。
database=None：不讀也不寫反例資料庫。CI runner 每次都是新機器，資料庫本來就是空的；
本機若開著資料庫，第一次失敗的反例會被重播，這個測試就不再「時好時壞」（見本章踩雷）。
不設 derandomize：seed 由 --hypothesis-seed 決定；不給就每次隨機。
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from tabsplit.settle import settle

balances = st.lists(st.integers(min_value=-1000, max_value=1000), min_size=1, max_size=8).map(
    lambda xs: {f"p{i}": v for i, v in enumerate([*xs, -sum(xs)])}
)


@settings(database=None, max_examples=100)
@given(balances)
def test_settle_every_transfer_positive(b: dict[str, int]) -> None:
    for t in settle(b):
        assert t.minor > 0, t
