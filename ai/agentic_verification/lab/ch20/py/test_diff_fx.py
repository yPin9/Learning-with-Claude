"""Hypothesis 驅動的差分測試：fx.convert vs Decimal 參考實作。

受測實作由環境變數 FX_IMPL 決定：tabsplit.fx（預設，原版）或 fx_fixed（修好 B3、B4 的版本）。
"""

import importlib
import os
from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

from ref_fx import ref_convert
from tabsplit.money import Money

convert = importlib.import_module(os.environ.get("FX_IMPL", "tabsplit.fx")).convert

CUR = st.sampled_from(["USD", "EUR", "JPY", "KWD"])
MINOR = st.integers(min_value=-10**12, max_value=10**12)
RATE = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(10000), places=6)  # 正數、最多 6 位小數


def same(minor: int, frm: str, to: str, rate: Decimal) -> None:
    assert convert(Money(minor, frm), to, rate) == Money(ref_convert(minor, frm, to, rate), to)


@settings(max_examples=500, database=None)
@given(MINOR, CUR, CUR, RATE)
def test_naive(minor, frm, to, rate):
    """第一版：什麼組合都丟。"""
    same(minor, frm, to, rate)


@settings(max_examples=500, database=None)
@given(MINOR, CUR, CUR, RATE)
def test_cross_currency(minor, frm, to, rate):
    """只看「真的要換算」的路徑。"""
    if frm != to:
        same(minor, frm, to, rate)


@settings(max_examples=500, database=None)
@given(MINOR, CUR, CUR, RATE)
def test_in_domain(minor, frm, to, rate):
    """只產生規格有定義的輸入：同幣別時 rate 必須是 1。"""
    same(minor, frm, to, Decimal(1) if frm == to else rate)
