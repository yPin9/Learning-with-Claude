"""能撐幾個月：五種算法，以及照帳單日期排出來的現金路徑。"""
import numpy as np
from ledger import BASE, DEC, OFF, PREPAY, costs, fin, renewals, revenue
from pslib.fmt import table, wan

CASH = float(fin.cash_end.iloc[-1]); FLOOR = 3_000_000               # 紅線 300 萬是案例設定
half = -fin.net_cash_flow.iloc[-6:].mean(); last = -fin.net_cash_flow.iloc[-1]; loss = costs[DEC] - fin.mrr.iloc[-1] - fin.jobs_revenue.iloc[-1]
print(f"[同一個帳戶，{wan(CASH)}，五種跑道]")
table([[n, wan(b, 1), "用不完" if b <= 0 else f"{CASH / b:.1f} 個月"] for n, b in (("只看 11 月的現金流", -fin.net_cash_flow.iloc[-2]), ("最近六個月平均現金流", half), ("12 月的月費與費用（本課口徑）", loss), ("12 月，活動客戶照實收價認列", costs[DEC] - revenue[DEC]), ("只看 12 月的現金流", last))], ["", "每月流出", "能撐"])

ren = renewals(); jobs = float(fin.jobs_revenue.iloc[-1]); mon = float(fin.mrr.iloc[-1]) - ren.sum() - BASE


def path(months=18, again=False, fee=1.0):
    """收入與費用都停在 2026-12：沒有新客、沒有人走。again：11 月再辦一次同樣的活動。回傳每月月底現金與當月收款。"""
    bal, out, got = CASH, [], []
    for t in range(months):
        cal = t % 12 + 1; free = t < 10                                  # 2027-01 到 10 月，參加活動的人不用付錢
        c = mon + ren[cal] * 12 + jobs + (0 if free else BASE)
        if again and t >= 10: c += (PREPAY - BASE) if t == 10 else -BASE
        got.append(c); bal += c - costs[DEC] * fee; out.append(bal)
    return np.array(out), np.array(got)


lab = [f"{2027 + t // 12}-{t % 12 + 1:02d}" for t in range(18)]
a, ga = path(); b, gb = path(again=True); line = CASH - loss * np.arange(1, 19)
print("[照帳單日期排] 假設收入與費用停在 12 月的樣子，沒有新客也沒有人走；萬元")
table([[lab[t], f"{ga[t] / 1e4:,.0f}", f"{line[t] / 1e4:,.0f}", f"{a[t] / 1e4:,.0f}", f"{b[t] / 1e4:,.0f}"] for t in (0, 1, 2, 3, 5, 8, 9, 10, 11, 12, 14, 15)], ["", "收款", "每月固定短少 115 萬", "帳單日期", "11 月再辦一次活動"])
first = lambda x, v: next((lab[t] for t in range(len(x)) if x[t] < v), "18 個月內沒有")
for n, x in (("每月固定短少", line), ("帳單日期", a), ("再辦一次", b)): print(f"  {n}：跌破 {wan(FLOOR)} 在 {first(x, FLOOR)}，用完在 {first(x, 0)}")
if abs((mon + ren.sum() + BASE) - fin.mrr.iloc[-1]) > 1: raise SystemExit("三種客戶加起來不等於月費")
