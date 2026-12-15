"""CrossHair 用的包裝：PEP 316 風格的契約寫在 docstring。"""
from fixed import allocate_fixed
from tabsplit.allocate import allocate
from tabsplit.money import Money


def sum_only(total: int, ws: list[int]) -> list[int]:
    """
    pre: 1 <= len(ws) <= 3
    pre: all(0 <= w <= 3 for w in ws) and sum(ws) > 0
    post: sum(__return__) == total
    """
    return [m.minor for m in allocate(Money(total, "USD"), ws)]


def sum_and_fair(total: int, ws: list[int]) -> list[int]:
    """
    pre: 1 <= len(ws) <= 3
    pre: all(0 <= w <= 3 for w in ws) and sum(ws) > 0
    post: sum(__return__) == total
    post: all(abs(__return__[i] - __return__[j]) <= 1 for i in range(len(ws)) for j in range(len(ws)) if ws[i] == ws[j])
    """
    return [m.minor for m in allocate(Money(total, "USD"), ws)]


def fixed_sum_and_fair(total: int, ws: list[int]) -> list[int]:
    """
    pre: 1 <= len(ws) <= 3
    pre: all(0 <= w <= 3 for w in ws) and sum(ws) > 0
    post: sum(__return__) == total
    post: all(abs(__return__[i] - __return__[j]) <= 1 for i in range(len(ws)) for j in range(len(ws)) if ws[i] == ws[j])
    """
    return allocate_fixed(total, ws)
