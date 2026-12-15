"""多幣別帳本結算：支出可以用不同幣別記，結算時每個人用自己選的幣別付款或收款。

一本帳有一個帳本幣別 base。名詞：
  expenses  list[Expense]（tabsplit.parse.Expense：payer、amount（Money）、weights（dict[str, int]））
  base      帳本幣別，必須是 EXPONENT 裡的幣別
  rates     dict[str, Decimal]；rates[X] = 1 單位 X 值多少單位 base。
            例：base 是 USD 時，rates["JPY"] = Decimal("0.0067") 表示 1 JPY = 0.0067 USD。
  prefs     dict[str, str]；每個人的結算幣別。沒列出的人用 base。

規格：
L1 換算：幣別不是 base 的支出先換成 base 的最小單位：
   精確值 = amount.minor × rates[X] × 10^(EXPONENT[base] − EXPONENT[X])，四捨六入五成雙到整數。
   幣別就是 base 的支出不換算（不需要 rates[base]）。
L2 分攤：換算後的金額用 tabsplit.allocate.allocate 依 weights 的順序（dict 的插入順序）分給參與者。
   付款人的淨額加上整筆換算後的金額；每位參與者的淨額減去自己分到的那份（付款人也可能是參與者）。
L3 淨額：ledger_balances 回傳每個人的淨額（base 的最小單位）。出現在任何一筆支出（付款人或參與者）的人
   都要出現在結果裡，即使淨額是 0；沒出現過的人不出現。淨額總和必須是 0。
L4 結算：settle_ledger 的轉帳就是 tabsplit.settle.settle(ledger_balances(...)) 的結果，順序相同；
   每筆的 amount 是該筆轉帳的 base 金額。
L5 報價：每筆轉帳另外給 pay（付款人 src 的結算幣別）與 receive（收款人 dst 的結算幣別）：
   結算幣別 C 等於 base 時，報價就是 amount 本身；否則
   精確值 = amount.minor × 10^(EXPONENT[C] − EXPONENT[base]) ÷ rates[C]，四捨六入五成雙到整數。
L6 精確：L1、L5 的精確值一律以有理數計算，結果不得受 Decimal 預設 28 位有效數字或 float 精度影響
   （金額可以非常大）。
L7 錯誤：以下情況丟 ValueError，不得丟其他例外：
   - base 不在 EXPONENT；prefs 的任何值不在 EXPONENT；
   - 需要換算的幣別（支出幣別或 prefs 的值，且不等於 base）不在 rates 裡；
   - 換算用到的匯率不是有限的正數；
   - rates 裡有 base，而且 rates[base] 不等於 1。
   weights 不合法時，沿用 allocate 丟出的 ValueError。
L8 不修改任何輸入（expenses、rates、prefs）。
"""

# 參考實作（Final Project 的差分預言與 task 驗證用）。換算的核心是 round_div：整數 n/d 四捨六入五成雙，
# Dafny 版（solution/gates/g3/Ledger.dfy 的 RoundHalfEvenDiv）證明了同一個性質。

from dataclasses import dataclass
from decimal import Decimal

from tabsplit.allocate import allocate
from tabsplit.money import EXPONENT, Money
from tabsplit.parse import Expense
from tabsplit.settle import settle


@dataclass(frozen=True)
class Payment:
    src: str
    dst: str
    amount: Money  # base
    pay: Money  # src 的結算幣別
    receive: Money  # dst 的結算幣別


def round_div(n: int, d: int) -> int:
    """n / d 四捨六入五成雙（d > 0）。只用整數：沒有精度上限。"""
    q, r = divmod(n, d)  # Python 的 divmod 向負無限大取整：0 <= r < d
    if 2 * r > d or (2 * r == d and q % 2 == 1):
        q += 1
    return q


def _ratio(cur: str, rates: dict[str, Decimal]) -> tuple[int, int]:
    """幣別 cur 的匯率，化成最簡整數比 (p, q)：1 cur = p/q base。檢查 L7。"""
    if cur not in rates:
        raise ValueError(f"missing rate for {cur}")
    rate = rates[cur]
    if not rate.is_finite() or rate <= 0:
        raise ValueError(f"rate for {cur} must be a finite positive Decimal: {rate!r}")
    return rate.as_integer_ratio()


def _check(base: str, rates: dict[str, Decimal], prefs: dict[str, str]) -> None:
    if base not in EXPONENT:
        raise ValueError(f"unknown base currency: {base}")
    if base in rates and rates[base] != 1:
        raise ValueError("rates[base] must be 1")
    for cur in prefs.values():
        if cur not in EXPONENT:
            raise ValueError(f"unknown currency in prefs: {cur}")
        if cur != base:
            _ratio(cur, rates)


def to_base(m: Money, base: str, rates: dict[str, Decimal]) -> int:
    """L1：m 換成 base 的最小單位。"""
    if m.currency == base:
        return m.minor
    p, q = _ratio(m.currency, rates)
    s = EXPONENT[base] - EXPONENT[m.currency]
    n, d = m.minor * p, q
    if s >= 0:
        n *= 10**s
    else:
        d *= 10**-s
    return round_div(n, d)


def quote(minor: int, cur: str, base: str, rates: dict[str, Decimal]) -> Money:
    """L5：base 的 minor 換成 cur 的報價。"""
    if cur == base:
        return Money(minor, base)
    p, q = _ratio(cur, rates)
    s = EXPONENT[cur] - EXPONENT[base]
    n, d = minor * q, p
    if s >= 0:
        n *= 10**s
    else:
        d *= 10**-s
    return Money(round_div(n, d), cur)


def ledger_balances(expenses: list[Expense], base: str, rates: dict[str, Decimal]) -> dict[str, int]:
    _check(base, rates, {})
    bal: dict[str, int] = {}
    for e in expenses:
        amt = to_base(e.amount, base, rates)
        names = list(e.weights)
        shares = allocate(Money(amt, base), [e.weights[n] for n in names])
        bal[e.payer] = bal.get(e.payer, 0) + amt
        for n, s in zip(names, shares):
            bal[n] = bal.get(n, 0) - s.minor
    return bal


def settle_ledger(
    expenses: list[Expense], base: str, rates: dict[str, Decimal], prefs: dict[str, str]
) -> list[Payment]:
    _check(base, rates, prefs)
    out: list[Payment] = []
    for t in settle(ledger_balances(expenses, base, rates)):
        src_cur, dst_cur = prefs.get(t.src, base), prefs.get(t.dst, base)
        out.append(Payment(t.src, t.dst, Money(t.minor, base),
                           quote(t.minor, src_cur, base, rates), quote(t.minor, dst_cur, base, rates)))
    return out
