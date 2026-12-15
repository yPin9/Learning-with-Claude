"""結算：從每個人的淨額（正 = 別人欠他，負 = 他欠別人）算出轉帳清單。

規格：
1. 照轉帳清單轉完之後，每個人的淨額都歸零。
2. 每筆轉帳金額都大於 0。
3. 轉帳筆數不超過「非零淨額人數 - 1」。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    src: str
    dst: str
    minor: int


def settle(balances: dict[str, int]) -> list[Transfer]:
    if sum(balances.values()) != 0:
        raise ValueError("balances must sum to zero")
    creditors = sorted(((v, k) for k, v in balances.items() if v > 0), reverse=True)
    debtors = sorted(((-v, k) for k, v in balances.items() if v < 0), reverse=True)
    out: list[Transfer] = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        owe, d = debtors[i]
        due, c = creditors[j]
        amt = min(owe, due)
        out.append(Transfer(d, c, amt))
        debtors[i] = (owe - amt, d)
        creditors[j] = (due - amt, c)
        if debtors[i][0] == 0:
            i += 1
        elif creditors[j][0] == 0:
            j += 1
    return out
