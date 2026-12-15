"""Ch 24 §2：把 allocate 手翻成整數算式，讓 Z3 證明「總和守恆」、反駁「公平性」。

注意：Z3 檢查的是這份「模型」，不是 tabsplit 的 Python 原始碼。
模型和原始碼之間的對應靠我們手翻；最後一段把 Z3 找到的反例丟回真的 allocate 重跑。
"""

import sys
from pathlib import Path

from z3 import And, If, Implies, Int, Not, Optimize, Solver, Sum, sat

N = 3  # 參與人數：模型是「固定 N 人」的，證明只對 N = 3 成立


def allocate_model(total, ws, fixed: bool):
    """回傳 N 個 Z3 整數式。Int / Int 是 SMT-LIB 的 div；除數 > 0 時和 Python // 相同。"""
    wsum = Sum(ws)
    shares = [total * w / wsum for w in ws]
    remainder = total - Sum(shares)
    if not fixed:  # tabsplit 原版（B1）：零頭全給第一個人
        return [shares[0] + remainder] + shares[1:]
    out, rem = [], remainder  # 修正版（同 Ch 23 的 fixed.py）：零頭逐一 +1 給權重 > 0 的人
    for s_i, w in zip(shares, ws):
        give = And(rem > 0, w > 0)
        out.append(If(give, s_i + 1, s_i))
        rem = If(give, rem - 1, rem)
    return out


total = Int("total")
ws = [Int(f"w{i}") for i in range(N)]
pre = [w >= 0 for w in ws] + [Sum(ws) > 0]


def fair(shares):
    return And([Implies(ws[i] == ws[j], shares[i] - shares[j] <= 1)
                for i in range(N) for j in range(N) if i != j])


def show(m):  # 只印我們宣告的變數（模型裡還有 Z3 自己補的 div0/mod0）
    return {str(v): m[v].as_long() for v in [total, *ws]}


for name, fixed in [("tabsplit 原版", False), ("修正版", True)]:
    sh = allocate_model(total, ws, fixed)
    for prop, formula in [("規格 1 總和守恆", Sum(sh) == total), ("規格 2 同權重差 <= 1", fair(sh))]:
        s = Solver()
        s.add(pre)
        s.add(Not(formula))  # 找反例
        r = s.check()
        verdict = {"unsat": "證明成立（N=3、任意整數）", "sat": "反例"}.get(str(r), str(r))
        print(f"{name:10} {prop:16} {r}  {verdict}", show(s.model()) if r == sat else "")

print("-- 用 Optimize 找「|total| 最小、權重總和最小」的 B1 反例")
sh = allocate_model(total, ws, fixed=False)
opt = Optimize()
opt.add(pre)
opt.add(Not(fair(sh)))
abs_total = If(total >= 0, total, -total)
opt.minimize(abs_total)
opt.minimize(Sum(ws))
print(opt.check(), show(opt.model()))
m = show(opt.model())

print("-- 把 Z3 的反例丟回真的 tabsplit.allocate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tabsplit" / "src"))
from tabsplit.allocate import allocate  # noqa: E402
from tabsplit.money import Money  # noqa: E402

weights = [m[f"w{i}"] for i in range(N)]
real = [x.minor for x in allocate(Money(m["total"], "USD"), weights)]
model_val = [opt.model().eval(e).as_long() for e in sh]
print(f"allocate({m['total']}, {weights}) -> {real}；模型算出 {model_val}；一致={real == model_val}")
