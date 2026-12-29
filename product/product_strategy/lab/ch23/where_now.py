"""600 萬以外，公司去年下半年的錢和人已經放在哪裡。維持現狀也是一種投資決定。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, pnl, unit
from pslib.fmt import table

BUCKET = {"排班": "核心", "出勤": "相鄰", "AI 助理": "相鄰", "徵才": "新市場"}                   # 桶子沿用 bets.csv 的分法
p = pnl.product_pnl("不分攤"); year = lambda x: x / 6 * 12 / 1e4                                   # 2026 下半年 → 一年的速度，萬元
if set(p) != set(BUCKET): sys.exit(f"有產品沒有分桶：{set(p) ^ set(BUCKET)}")
rd = {k: year(v["rd"]) for k, v in p.items()}; tot = sum(rd.values())
print("[已經在花的研發] 照 2026 下半年的速度算一年，萬元；人力分配是案例假設")
table([[k, BUCKET[k], f"{pnl.PEOPLE[k]}", f"{rd[k]:,.0f}", f"{rd[k] / tot:.0%}", f"{year(v['contribution']):+,.0f}"] for k, v in p.items()], ["", "桶子", "人", "研發", "占研發", "一年貢獻"])
b = {x: sum(rd[k] for k in rd if BUCKET[k] == x) / tot for x in ("核心", "相鄰", "新市場")}; print("  合成桶子：" + "、".join(f"{k} {v:.0%}" for k, v in b.items()))
cac = unit.allocate_cac("2026-01", "2026-12"); c = data.customers(); n = c[c.start_month >= "2026-01"].segment.value_counts(); a = {s: cac[s] * n[s] / 1e4 for s in data.SEGMENTS}
print("[已經在花的獲客] 2026 年，萬元：" + "、".join(f"{s} {v:,.0f}" for s, v in a.items()) + f"，合計 {sum(a.values()):,.0f}")
run = tot + sum(a.values()); print(f"[放在一起] 研發加獲客一年 {run:,.0f} 萬；新的額度 {data.BUDGET} 萬，占全部 {data.BUDGET / (run + data.BUDGET):.0%}")
f = data.load("finance_monthly").iloc[-1]; burn = -(f.mrr + f.jobs_revenue - f[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum()) / 1e4; cash = f.cash_end / 1e4
print(f"[跑道] 現金 {cash:,.0f} 萬、每月短少 {burn:.0f} 萬：{cash / burn:.0f} 個月；如果 {data.BUDGET} 萬全是額外花的錢：{(cash - data.BUDGET) / burn:.0f} 個月")
