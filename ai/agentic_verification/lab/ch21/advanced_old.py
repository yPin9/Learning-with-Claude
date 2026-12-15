"""進階：會「改動輸入」的函式，後置條件要比較『呼叫前』與『呼叫後』→ icontract.snapshot（Eiffel 的 old）。

用法：PYTHONPATH=../tabsplit/src python advanced_old.py
"""

import os

import icontract

from tabsplit.settle import Transfer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")) + os.sep


@icontract.snapshot(lambda balances: sum(balances.values()), name="total")
@icontract.snapshot(lambda balances: dict(balances), name="before")
@icontract.ensure(lambda OLD, balances: sum(balances.values()) == OLD.total, "轉帳不改變總額")
@icontract.ensure(
    lambda OLD, balances, transfers: all(
        balances[k] == OLD.before[k]
        + sum(t.minor for t in transfers if t.src == k)
        - sum(t.minor for t in transfers if t.dst == k)
        for k in balances),
    "每個人的淨額照轉帳清單變動",
)
def apply_transfers(balances: dict[str, int], transfers: list[Transfer]) -> None:
    """就地套用轉帳。一個 agent 常見的漏寫：只加了付款人，忘了扣收款人。"""
    for t in transfers:
        balances[t.src] += t.minor
        # balances[t.dst] -= t.minor   ← 漏掉這行


try:
    apply_transfers({"alice": 500, "bob": -300, "carol": -200},
                    [Transfer("bob", "alice", 300), Transfer("carol", "alice", 200)])
except icontract.ViolationError as e:
    print(str(e).replace(ROOT, "lab/"))
