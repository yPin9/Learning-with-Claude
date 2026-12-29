"""600 萬是不是額外支出：把示範組合拆成「本來就在付的薪水」和「多花的現金」，再看跑道。拆法是案例設定。"""
import numpy as np
from model import BASE, CASH, FLOOR, L, WAN, first, run
from pslib import data
from pslib.fmt import table

WEEK = float(L.fin.rd.iloc[-1]) * 3 / data.CAPACITY / WAN                                     # 一人週的研發費用，萬元（第 25 章的 6.9 萬）
ITEMS = [("B2 第一段：匯出、一家", 8, 80), ("B2 第二段：完整串接、一家", 10, 110), ("B2 第三段：做成通用、第二套系統", 14, 180), ("B9 徵才下架", 2, 45), ("保留款", 0, 185)]   # （項目, 現有工程師人週, 合計萬元）
if sum(x[2] for x in ITEMS) != data.BUDGET: raise SystemExit("拆開之後加不回 600 萬")
rows = [[n, f"{t}", f"{w}", f"{w * WEEK:.0f}", f"{t - w * WEEK:.0f}"] for n, w, t in ITEMS]; own = sum(w for _, w, _ in ITEMS) * WEEK; new = data.BUDGET - own; sure = new - 185
print(f"[600 萬拆開] 萬元；一人週 {WEEK:.1f} 萬"); table(rows + [["合計", f"{data.BUDGET}", f"{sum(w for _, w, _ in ITEMS)}", f"{own:.0f}", f"{new:.0f}"]], ["", "提案寫的", "現有人週", "本來就在付", "多花的現金"])
loss = -float(L.fin.mrr.iloc[-1] + L.fin.jobs_revenue.iloc[-1] - L.costs[-1]) / WAN; cash = CASH / WAN
print("[跑道] 先用「每月短少 115 萬」的口徑；右邊兩欄用第 34 章的模型（中間值）")
R = []
for n, x in (("不投資", 0), ("600 萬全部當成額外支出", 600), ("示範組合，保留款沒動", sure), ("示範組合，保留款花完", new)): b = run({**BASE, "投資的額外現金": x * WAN}, 30); R.append([n, f"{x:.0f}", f"{(cash - x) / loss:.1f} 個月", f"{b[11] / WAN:,.0f}", first(b, FLOOR)])
table(R, ["", "多花的現金", "照每月短少 115 萬", "12 月底現金", "跌破 300 萬"])
