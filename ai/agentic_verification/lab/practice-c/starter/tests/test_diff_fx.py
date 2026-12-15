"""練習 C：fx.convert 對 Ch 20 的 Decimal 參考實作做差分。

tests/ref_fx.py 是 Ch 20 的 ref_fx.py 原封不動（check.sh 也會用原版覆蓋它）：
  ref_convert(minor, frm, to, rate) -> int   精確十進位、只捨入一次、五成雙；prec=100，不精確就丟 decimal.Inexact
要決定的事：產生器的範圍（參考實作的有效範圍在哪？）、同幣別怎麼比（規格歧義）、參考實作丟 Inexact 時算什麼。
"""

from decimal import Decimal, Inexact  # noqa: F401

from hypothesis import given, reject  # noqa: F401
from hypothesis import strategies as st  # noqa: F401
from ref_fx import ref_convert  # noqa: F401

from tabsplit.fx import convert  # noqa: F401
from tabsplit.money import Money  # noqa: F401

# TODO
