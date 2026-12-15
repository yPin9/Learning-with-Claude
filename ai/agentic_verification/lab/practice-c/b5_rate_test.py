"""練習 C：B5 的偵測率。三種寫法的「每筆 > 0」property，跑在只留 B5 的變體上（b5_rate.sh 呼叫）。
檔名用 *_test.py：Hypothesis 會從「不像測試檔」的模組收集字面常數，影響產生結果（Ch 15）。"""

from hypothesis import example, given
from hypothesis import strategies as st

from tabsplit.settle import settle


@st.composite
def balances(draw, lo=-1000, hi=1000, min_size=1):
    vals = draw(st.lists(st.integers(lo, hi), min_size=min_size, max_size=6))
    vals.append(-sum(vals))
    return {f"p{i}": v for i, v in enumerate(vals)}


@given(balances())
def test_wide(bal):
    """Ch 16 原樣：-1000..1000、1–7 人。"""
    assert all(t.minor > 0 for t in settle(bal))


@given(balances())
@example({"a": 100, "b": -100, "c": 50, "d": -50})
def test_wide_with_example(bal):
    """同上，加一個 @example。"""
    assert all(t.minor > 0 for t in settle(bal))


@given(balances(lo=-3, hi=3, min_size=3))
def test_small(bal):
    """縮小範圍：-3..3、至少 4 人。"""
    assert all(t.minor > 0 for t in settle(bal))
