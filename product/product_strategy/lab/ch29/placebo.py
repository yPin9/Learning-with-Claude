"""假裝每個月都有一個功能上線，用「上線前後三個月的全公司流失率」評分，看有幾次會被說成有效。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); m = cohorts.monthly_churn(c).set_index("month"); M = data.MONTHS; out = []
def rate(ms): return m.lost[ms].sum() / m.start[ms].sum()
def early(ms):
    """那三個月來的新客戶（不含開年半價），滿三個月還在的比例。"""
    g = c[c.start_month.isin(ms) & (c.promo == 0)]; g = g[g.start_i + 3 <= len(M) - 1]
    if g.empty: sys.exit("沒有滿三個月的新客戶")
    return 1 - (g.churned & (g.age <= 3)).mean()
for i in range(12, len(M) - 5):
    b, a = M[i - 3:i], M[i:i + 3]; out.append([M[i], rate(b), rate(a), early(b), early(a)])
if not out: sys.exit("沒有任何月份可以比")
x = np.array([r[1:] for r in out]); drop = (x[:, 1] - x[:, 0]) / x[:, 0]
print("[假裝在這個月上線] 前三個月 → 後三個月；什麼功能都沒有上"); table([[r[0], f"{pct(r[1])} → {pct(r[2])}", f"{d:+.0%}", f"{pct(r[3], 0)} → {pct(r[4], 0)}"] for r, d in zip(out, drop) if r[0] in ("2025-06", "2026-01", "2026-03", "2026-05", "2026-06", "2026-07")], ["", "全公司月流失率", "變化", "新客戶滿三個月還在（不含半價）"])
print(f"[{len(out)} 個假上線] 全公司流失率下降一成以上的有 {(drop <= -.1).sum()} 次，上升一成以上的有 {(drop >= .1).sum()} 次")
print(f"[換成只看新客戶] 前後差超過 5 個百分點的有 {(np.abs(x[:, 3] - x[:, 2]) > .05).sum()} 次，差最多的一次 {np.abs(x[:, 3] - x[:, 2]).max() * 100:.0f} 個百分點")
