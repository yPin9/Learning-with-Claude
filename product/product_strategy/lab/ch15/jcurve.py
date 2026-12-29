"""一家連鎖客戶的累計現金，以及「每月都簽幾家」時公司要先墊多少。只算獲客成本與貢獻毛利。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data, unit
from pslib.fmt import table

c = data.customers(); g = c[c.segment == "連鎖"]; m = data.mrr_matrix().loc[g.customer_id].to_numpy(); s = g.start_i.to_numpy()
cost = unit.allocate_cac("2026-01", data.LAST)["連鎖"]; new = (g.start_month >= "2026-01").to_numpy(); land = m[new, s[new]].mean(); H = 24
path = []
for t in range(H):                                            # 每個簽約家數平均，第 t 個月留下的貢獻毛利（含加店與離開）
    ok = s + t < len(data.MONTHS); now, was = m[ok, s[ok] + t], m[ok, s[ok]]
    path.append(land * now.sum() / was.sum() * (1 - data.PAY_RATE) - data.SERVICE["連鎖"] * (now > 0).mean())
one = np.cumsum(path) - cost
print("[一家連鎖] 簽約後第 n 個月的累計，萬元"); show = [1, 3, 6, 9, 12, 14, 18, 24]
top = max(abs(one.min()), one.max())
for n in show: v = one[n - 1]; w = int(round(18 * abs(v) / top)); print(f"  {n:>2} 月 {v / 1e4:>6.1f}  " + (" " * (18 - w) + "▒" * w + "│" if v < 0 else " " * 18 + "│" + "█" * w))
rows = []
for k in (3, 6):
    cash = np.cumsum([k * (sum(path[:t + 1]) - cost) for t in range(H)])       # 第 t 個月：付 k 家的獲客成本，收 t+1 個世代的毛利
    # sum(path[:t+1]) 是當月所有世代的毛利合計，因為第 j 個世代在第 t 個月正好走到 path[t-j]
    low = int(cash.argmin()); back = next((t + 1 for t in range(low, H) if cash[t] >= 0), None)
    rows.append([f"每月簽 {k} 家", f"{cash[low] / 1e4:,.0f} 萬", f"第 {low + 1} 個月", f"第 {back} 個月" if back else f"{H} 個月內回不來", f"{cash[-1] / 1e4:+,.0f} 萬"])
print("[從零開始，每個月都簽] 累計現金"); table(rows, ["", "最低點", "發生在", "回到零", "滿兩年"])
