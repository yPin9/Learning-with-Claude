"""解析一行帳目，例如：

    alice paid 12.50 USD for alice,bob,carol
    bob paid 3000 JPY for alice*2,bob     （*2 表示 alice 權重 2）
"""

from dataclasses import dataclass

import icontract

from tabsplit.money import Money, parse_amount


# 順序有意義：invariant 必須包在 @dataclass 外面（見 lab/ch21/pitfall_order.py）
@icontract.invariant(lambda self: self.payer != "" and "" not in self.weights, "名字不可為空字串")
@icontract.invariant(
    lambda self: all(n == n.strip() for n in self.weights),
    "我們補的條款：名字前後不得有空白（docstring 沒寫）",
)
@dataclass(frozen=True)
class Expense:
    payer: str
    amount: Money
    weights: dict[str, int]


def parse_line(line: str) -> Expense:
    head, _, tail = line.partition(" for ")
    payer, verb, amount, currency = head.split()
    if verb != "paid":
        raise ValueError(f"expected 'paid', got {verb!r}")
    weights: dict[str, int] = {}
    for part in tail.split(","):
        name, _, w = part.partition("*")
        weights[name] = weights.get(name, 0) + (int(w) if w else 1)
    return Expense(payer, parse_amount(amount, currency), weights)
