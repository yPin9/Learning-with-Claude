"""第 2 關的差分預言：L1–L5 的獨立參考實作。

刻意不 import 候選版的 tabsplit.allocate / settle：候選版若順手改壞它們，和它共用程式的預言會一起壞
（Ch 22 的「與實作同源的 oracle」）。allocate、settle 的演算法從 v1 逐字抄過來，輸入只讀 Expense 的屬性。
換算只用整數（round_div），沒有精度上限；它的性質由第 3 關的 Dafny 證明。
"""

from decimal import Decimal

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def round_div(n: int, d: int) -> int:
    q, r = divmod(n, d)
    if 2 * r > d or (2 * r == d and q % 2 == 1):
        q += 1
    return q


def to_base(minor: int, cur: str, base: str, rates: dict[str, Decimal]) -> int:
    if cur == base:
        return minor
    p, q = rates[cur].as_integer_ratio()
    s = EXP[base] - EXP[cur]
    return round_div(minor * p * 10 ** max(s, 0), q * 10 ** max(-s, 0))


def quote(minor: int, cur: str, base: str, rates: dict[str, Decimal]) -> int:
    if cur == base:
        return minor
    p, q = rates[cur].as_integer_ratio()
    s = EXP[cur] - EXP[base]
    return round_div(minor * q * 10 ** max(s, 0), p * 10 ** max(-s, 0))


def allocate(total: int, weights: list[int]) -> list[int]:  # v1 的 allocate（最大餘數法，同餘數依順序）
    wsum = sum(weights)
    shares = [total * w // wsum for w in weights]
    remainder = total - sum(shares)
    order = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % wsum), i))
    for i in order[:remainder]:
        shares[i] += 1
    return shares


def settle(balances: dict[str, int]) -> list[tuple[str, str, int]]:  # v1 的 settle
    creditors = sorted(((v, k) for k, v in balances.items() if v > 0), reverse=True)
    debtors = sorted(((-v, k) for k, v in balances.items() if v < 0), reverse=True)
    out = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        owe, d = debtors[i]
        due, c = creditors[j]
        amt = min(owe, due)
        out.append((d, c, amt))
        debtors[i] = (owe - amt, d)
        creditors[j] = (due - amt, c)
        if debtors[i][0] == 0:
            i += 1
        if creditors[j][0] == 0:
            j += 1
    return out


def balances(expenses, base: str, rates: dict[str, Decimal]) -> dict[str, int]:
    bal: dict[str, int] = {}
    for e in expenses:
        amt = to_base(e.amount.minor, e.amount.currency, base, rates)
        names = list(e.weights)
        bal[e.payer] = bal.get(e.payer, 0) + amt
        for n, s in zip(names, allocate(amt, [e.weights[n] for n in names])):
            bal[n] = bal.get(n, 0) - s
    return bal


def payments(expenses, base: str, rates: dict[str, Decimal], prefs: dict[str, str]):
    """回傳 [(src, dst, amount, (pay, 幣別), (receive, 幣別))]，全是整數與字串，方便和候選版比較。"""
    out = []
    for src, dst, amt in settle(balances(expenses, base, rates)):
        cs, cd = prefs.get(src, base), prefs.get(dst, base)
        out.append((src, dst, amt, (quote(amt, cs, base, rates), cs), (quote(amt, cd, base, rates), cd)))
    return out
