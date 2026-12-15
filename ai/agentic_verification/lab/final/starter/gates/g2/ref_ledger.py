"""第 2 關的差分預言：L1–L5 的獨立參考實作。（起始檔：TODO）

要求：
  - 不 import 候選版的 tabsplit.allocate / settle / fx：候選版若改壞它們，共用程式的預言會一起壞（Ch 22）。
    v1 的 allocate、settle 可以逐字抄進來。
  - 換算只用整數或 Fraction，不受 Decimal 28 位有效數字限制（L6）。
  - 介面：balances(expenses, base, rates) -> dict[str, int]
          payments(expenses, base, rates, prefs) -> [(src, dst, amount, (pay, 幣別), (receive, 幣別))]
"""

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def balances(expenses, base, rates):
    raise NotImplementedError("TODO")


def payments(expenses, base, rates, prefs):
    raise NotImplementedError("TODO")
