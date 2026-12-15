"""第 2 關：ledger.py 的 docstring 規格（L1–L8）逐條翻成 property。（起始檔：TODO）

命名：test_<條款>_<模式>_<內容>，模式 = diff（和 ref_ledger 差分）/ inv（不需要預言）/ mr（metamorphic）/ err。
check.sh 的 variants 會檢查：每一條條款至少有一個 property，而且刻意壞掉的實作要被對應的 property 抓到。
提示：
  - 金額同時抽一般範圍與 10^28 以上（L6）；匯率要有會產生 .5 平手的值（0.5、0.4、2.5、1.25……）。
  - L5 有一條不需要預言的 property：報價與精確值的距離 ≤ 1/2、剛好 1/2 時取偶數。第 3 關會證明它唯一決定答案。
  - 參數化測試的 id 用 ASCII（mutmut 3.10 會把非 ASCII 的 id 跳脫成 \\uXXXX，然後對不上）。
"""

import pytest

from tabsplit.ledger import ledger_balances, settle_ledger  # noqa: F401


@pytest.mark.skip(reason="TODO：把 L1–L8 寫成 property")
def test_TODO():
    pass
