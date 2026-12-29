"""同一批客戶的四個數字：月費、簽約額、認列收入、收款。先看一家，再看全公司。"""
from ledger import BASE, NOV, DEC, M, OFF, PREPAY, cash, costs, fin, gap, monthly, mrr, one, owed, left, owed_campaign, paid, revenue
from pslib.fmt import table, wan

p, u, b = one(1331); s = M.index("2026-07"); y = mrr.loc[1331]
print("[客戶 1331] 2026-07 簽約，年繳；元")
table([[M[j], f"{y.iloc[j]:,.0f}", f"{p[j]:,.0f}", f"{u[j]:,.0f}", f"{b[j]:,.0f}"] for j in range(s, len(M))], ["", "月費", "簽約額＝收款", "認列收入", "月底預收"])
print(f"  收了 {p.sum():,.0f}，服務掉 {u.sum():,.0f}，還欠 {b[-1]:,.0f} 元的服務")

w = lambda x: f"{x / 1e4:,.1f}"
print(f"\n[全公司] 萬元；收款用客戶明細重建，和財務表 36 個月最多差 {gap:.0f} 元")
sign = paid.copy(); sign[NOV] += PREPAY
table([[M[j], w(fin.mrr.iloc[j]), w(sign[j]), w(revenue[j]), w(cash[j]), w(cash[j] - revenue[j]), w(owed[j])] for j in range(DEC - 4, DEC + 1)],
      ["", "月費", "綁一年的簽約額", "認列收入", "收款", "收款−收入", "月底預收"])
if abs((cash - revenue).sum() - owed[-1]) > 1000: raise SystemExit("三年的收款減收入，不等於現在的預收")
print(f"[對帳] 三年收款合計 {wan(cash.sum(), 1)} − 認列收入合計 {wan(revenue.sum(), 1)} ＝ {wan((cash - revenue).sum(), 1)}，就是 12 月底的預收")
print(f"[12 月底的預收] 一般年繳 {wan(left[-1], 1)}＋十一月活動 {wan(owed_campaign[-1], 1)} ＝ {wan(owed[-1], 1)}，是現金 {wan(fin.cash_end.iloc[-1])} 的 {owed[-1] / fin.cash_end.iloc[-1]:.0%}")
print(f"[十一月收款的組成] 月繳 {wan(monthly[NOV] - BASE, 1)}、一般年繳 {wan(paid[NOV], 1)}、活動 {wan(PREPAY, 1)}、徵才 {wan(fin.jobs_revenue.iloc[NOV], 1)}")

bad = revenue.copy(); bad[NOV] += PREPAY - BASE * (1 - OFF); bad[DEC] -= BASE * (1 - OFF)
print("\n[做錯一次] 把活動收到的錢全部當成 11 月的收入")
table([[n, *(w(x[j] - costs[j]) for j in (NOV - 1, NOV, DEC))] for n, x in (("逐月認列", revenue), ("一次認完", bad), ("看現金流", cash))], ["當月損益（萬元）", "10 月", "11 月", "12 月"])
