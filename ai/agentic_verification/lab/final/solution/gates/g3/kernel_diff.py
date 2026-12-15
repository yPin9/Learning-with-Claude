"""第 3 關的後半：把「證明過的換算核心」接回候選版的 Python。

Dafny 證明的是 Ledger.dfy 裡的模型，不是候選版的 ledger.py。這支把 `dafny translate py` 產生的 RoundHalfEvenDiv
當預言，逐筆核對候選版的兩種換算：
  L1：一筆支出、付款人不在參與者裡 → ledger_balances 裡付款人的淨額 = 換算後的整筆金額
  L5：兩個人、債務人選了別的幣別 → settle_ledger 的 pay = 報價
輸入用固定 seed：一半一般金額、一半 10^28 以上（L6），匯率含會產生 .5 平手的值。
用法：python -I -B kernel_diff.py <translate 輸出資料夾> <候選版 src> [--n 2000] [--seed 0]
結束碼：0 全部一致；1 有不一致（印前 5 筆）；2 候選版在合法輸入上丟例外。
"""

import argparse
import random
import sys
from decimal import Decimal

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
RATES = ["0.5", "0.4", "2.5", "1.25", "0.8", "0.004", "0.0067", "150", "3", "0.3", "1.08", "0.0001"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dafny_py")
    ap.add_argument("src")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    sys.path[:0] = [a.dafny_py, a.src]
    from module_ import default__ as D  # noqa: PLC0415  Dafny 翻譯出來的模組都叫 module_

    from tabsplit.ledger import ledger_balances, settle_ledger  # noqa: PLC0415
    from tabsplit.money import Money  # noqa: PLC0415
    from tabsplit.parse import Expense  # noqa: PLC0415

    rnd = random.Random(a.seed)
    bad, checked = [], 0
    for i in range(a.n):
        base, cur = rnd.sample(sorted(EXP), 2)
        rate = Decimal(rnd.choice(RATES))
        minor = rnd.randint(1, 10**6) if i % 2 == 0 else rnd.randint(10**28, 10**40)
        p, q = rate.as_integer_ratio()
        try:
            # L1：cur → base。精確值 = minor × p/q × 10^s
            s = EXP[base] - EXP[cur]
            want = D.RoundHalfEvenDiv(minor * p * 10 ** max(s, 0), q * 10 ** max(-s, 0))
            got = ledger_balances([Expense("payer", Money(minor, cur), {"other": 1})], base, {cur: rate})["payer"]
            checked += 1
            if got != want:
                bad.append(f"L1 {minor} {cur}→{base} rate={rate}: 候選 {got}，證明過的核心 {want}")
            # L5：base → cur。debtor 欠 amt（base），選 cur 付款。精確值 = amt × q/p × 10^s'
            amt = minor
            s2 = EXP[cur] - EXP[base]
            want = D.RoundHalfEvenDiv(amt * q * 10 ** max(s2, 0), p * 10 ** max(-s2, 0))
            [pay] = settle_ledger([Expense("creditor", Money(amt, base), {"debtor": 1})], base, {cur: rate}, {"debtor": cur})
            checked += 1
            if pay.pay != Money(want, cur):
                bad.append(f"L5 {amt} {base}→{cur} rate={rate}: 候選 {pay.pay.minor}，證明過的核心 {want}")
        except Exception as e:  # noqa: BLE001  合法輸入上丟任何例外都算候選版錯
            print(f"kernel_diff: 合法輸入丟出 {type(e).__name__}: {e}（{minor} {cur}/{base} rate={rate}）")
            return 2
    print(f"kernel_diff: 核對 {checked} 筆換算（seed={a.seed}），不一致 {len(bad)} 筆")
    for b in bad[:5]:
        print("  " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
