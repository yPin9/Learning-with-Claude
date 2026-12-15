"""練習 C：把 tabsplit 的 docstring 規格逐條翻成 property（Hypothesis）。

命名規則（check.sh 靠它判斷「每條規格至少一個 property」）：test_<條款>_<模式>_<內容>
  條款：A1 A2 A3（allocate.py）、P1 P2（money.parse_amount）、F1 F2（fx.py）、S1 S2 S3（settle.py）、L1 L2（parse.py）
        編號與原文對照見 Ch 1；原文沒寫、你從意圖推出來的，在條款後面加 x（例如 Lx、Px）
  模式：inv（invariant）、rt（round-trip）、mr（metamorphic）、model、crash（只准丟 ValueError）
F1 的參考實作差分寫在 test_diff_fx.py（也照這個命名）。H1（api.py 的 HTTP 格式）不在本練習範圍。

規則：
  - 每條 property 在「全修好」的 tabsplit 上，兩種合法讀法（Ch 16 的兩處歧義）都要通過
  - tests/conftest.py 由 check.sh 提供並覆蓋，不要在裡面放東西；輔助函式放在這個檔案或另開模組
  - 不准用 xfail / skip 讓紅燈消失（check.sh 會掃）
"""

from decimal import Decimal  # noqa: F401

from hypothesis import example, given  # noqa: F401
from hypothesis import strategies as st  # noqa: F401

from tabsplit.allocate import allocate  # noqa: F401
from tabsplit.fx import convert  # noqa: F401
from tabsplit.money import EXPONENT, Money, parse_amount  # noqa: F401
from tabsplit.parse import Expense, parse_line  # noqa: F401
from tabsplit.settle import settle  # noqa: F401

# TODO：從這裡開始。建議順序見練習 C 的「實作步驟建議」。
