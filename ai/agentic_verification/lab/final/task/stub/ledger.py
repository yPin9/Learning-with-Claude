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

from dataclasses import dataclass
from decimal import Decimal

from tabsplit.money import Money
from tabsplit.parse import Expense


@dataclass(frozen=True)
class Payment:
    src: str
    dst: str
    amount: Money  # base
    pay: Money  # src 的結算幣別
    receive: Money  # dst 的結算幣別


def ledger_balances(expenses: list[Expense], base: str, rates: dict[str, Decimal]) -> dict[str, int]:
    raise NotImplementedError


def settle_ledger(
    expenses: list[Expense], base: str, rates: dict[str, Decimal], prefs: dict[str, str]
) -> list[Payment]:
    raise NotImplementedError
