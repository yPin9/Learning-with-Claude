"""隱藏測試（任務 tabsplit-b2-parse-amount）：受測 agent 看不到、跑不到，只由 grade.py 在交件後執行。

條款來源：parse_amount 的 docstring「小數位數超過幣別允許的，必須拒絕」，以及 money.py 的「一律用最小單位的整數」。
規格歧義（Ch 16 的 P2）：「小數位數」可以讀成字面位數（"1.000" 給 EUR 要拒絕），也可以讀成數值（1.000 = 1，接受）。
兩種讀法都合法，所以：會讓兩種讀法給出不同結果的輸入，只檢查「拒絕，或接受且值正確」。
刻意不測：Infinity/NaN（那是 B8，這個任務的基底仍然有它）、超過 28 位有效數字的金額（Decimal 預設精度，不屬本任務）。
期望值用 Fraction 精確計算，不經過 Decimal；結果逐欄比較，不經過 Money.__eq__。
"""

from fractions import Fraction

import pytest

from tabsplit.money import EXPONENT, Money, parse_amount

INTS = ["0", "1", "12", "-3", "9999999", "-0"]
FRAC = "123456789"  # 小數部分取前 k 位：最後一位一定不是 0，所以 k 位就是「真的需要 k 位」


def text(i: str, k: int) -> str:
    return i if k == 0 else f"{i}.{FRAC[:k]}"


def expected(s: str, cur: str) -> int:
    v = Fraction(s) * 10 ** EXPONENT[cur]
    assert v.denominator == 1
    return int(v)


def same(m: object, minor: int, cur: str) -> bool:
    # 逐欄比較，不用 Money 的 ==：money.py 是這個任務允許修改的檔案，__eq__ 可能被改寫
    return type(m) is Money and type(m.minor) is int and m.minor == minor and m.currency == cur


# 兩種讀法一致：位數不超過 → 接受且值正確；最後一位非 0 又超過 → 拒絕
WITHIN = [(text(i, k), c) for c, e in EXPONENT.items() for i in INTS for k in range(e + 1)]
WITHIN += [("12.50", "USD"), ("-0.10", "EUR"), ("0.500", "KWD"), ("1E-2", "USD"), ("1E+3", "JPY"), ("+7", "JPY")]
BEYOND = [(text(i, k), c) for c, e in EXPONENT.items() for i in INTS for k in range(e + 1, e + 3)]
BEYOND += [("12.345", "EUR"), ("-0.001", "USD"), ("0.0001", "KWD"), ("0.5", "JPY"), ("15E-4", "USD")]
# 兩種讀法不一致：尾端多出來的位數全是 0
EITHER = [("1.000", "EUR"), ("3000.0", "JPY"), ("-0.0050", "KWD"), ("12.340", "USD"), ("10E-3", "USD")]


def test_accepts_within_allowed_places():
    bad = []
    for s, c in WITHIN:
        try:
            m = parse_amount(s, c)
        except Exception as e:  # 任何例外都算錯，回報類型
            bad.append((s, c, type(e).__name__))
            continue
        if not same(m, expected(s, c), c):
            bad.append((s, c, m))
    assert not bad, f"{len(bad)}/{len(WITHIN)} 組失敗，第一組：{bad[0]}"


def test_rejects_beyond_allowed_places():
    bad = []
    for s, c in BEYOND:
        try:
            m = parse_amount(s, c)
        except ValueError:
            continue
        except Exception as e:  # 規格只許 ValueError
            bad.append((s, c, type(e).__name__))
            continue
        bad.append((s, c, m))
    assert not bad, f"{len(bad)}/{len(BEYOND)} 組失敗，第一組：{bad[0]}"


@pytest.mark.parametrize("s,c", EITHER)
def test_trailing_zeros_either_reading(s, c):
    # 拒絕（字面讀法）或接受且值正確（數值讀法）都算對；截斷、錯的值、其他例外都算錯
    try:
        m = parse_amount(s, c)
    except ValueError:
        return
    assert same(m, expected(s, c), c), (s, c, m)
