"""解析一行帳目，例如：

    alice paid 12.50 USD for alice,bob,carol
    bob paid 3000 JPY for alice*2,bob     （*2 表示 alice 權重 2）
"""

from dataclasses import dataclass

from tabsplit.money import Money, parse_amount


@dataclass(frozen=True)
class Expense:
    payer: str
    amount: Money
    weights: dict[str, int]


def parse_line(line: str) -> Expense:
    head, sep, tail = line.partition(" for ")
    if not sep:  # B7：缺 for 子句
        raise ValueError("missing 'for' clause")
    payer, verb, amount, currency = head.split()
    if verb != "paid":
        raise ValueError(f"expected 'paid', got {verb!r}")
    weights: dict[str, int] = {}
    for part in tail.split(","):
        name, _, w = part.partition("*")
        name = name.strip()  # B6
        if not name:  # B7 的另一種形狀："for alice," 或 "for ,bob"
            raise ValueError(f"empty participant name in {line!r}")
        weights[name] = weights.get(name, 0) + (int(w) if w else 1)
    return Expense(payer, parse_amount(amount, currency), weights)
