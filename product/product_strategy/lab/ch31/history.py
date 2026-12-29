"""徵才上線以來的帳，以及如果當初寫了停損條件，哪一天會響。研發人力照 2026 下半年的 3 人回推，是假設。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, pnl
from pslib.fmt import bar, pct, table, wan

f = data.load("finance_monthly").set_index("month"); d = data.load("direct_costs"); cost = d[d["product"] == "徵才"].set_index("month").amount
UP = "2024-06"; rev = f.jobs_revenue[UP:]; share = pnl.PEOPLE["徵才"] / sum(pnl.PEOPLE.values()); rd = f.rd[UP:] * share; fee = rev * data.PAY_RATE
if len(rev) != len(cost): sys.exit(f"收入 {len(rev)} 個月、直接成本 {len(cost)} 個月，對不起來")
halves = [("2024 下半", "2024-06", "2024-12"), ("2025 上半", "2025-01", "2025-06"), ("2025 下半", "2025-07", "2025-12"), ("2026 上半", "2026-01", "2026-06"), ("2026 下半", "2026-07", "2026-12")]
print("[徵才上線以來] 每月平均，萬元；2024 下半從 6 月起算")
table([[n, f"{rev[a:b].mean() / 1e4:.1f}", bar(rev[a:b].mean(), 80000, 16), f"{(cost[a:b] + fee[a:b]).mean() / 1e4:.1f}", f"{rd[a:b].mean() / 1e4:.1f}", f"{(rev - cost - fee - rd)[a:b].mean() / 1e4:+.1f}"] for n, a, b in halves], ["", "收入", "", "直接成本", "研發 3 人", "貢獻"])
print(f"[合計 {len(rev)} 個月] 收入 {wan(rev.sum())}，直接成本 {wan((cost + fee).sum())}，研發約 {wan(rd.sum())}；最高的一個月是 {rev.idxmax()}，{rev.max():,} 元")
q = rev.rolling(3).mean(); M = list(rev.index)
RULES = {"上線滿 12 個月，收入要付得起一位研發": (12, lambda i: q.iloc[i] - (cost + fee).iloc[i] >= rd.iloc[i] / 3), "上線滿 18 個月，收入要付得起兩位研發": (18, lambda i: q.iloc[i] - (cost + fee).iloc[i] >= rd.iloc[i] * 2 / 3),
         "滿 12 個月以後，連兩季收入沒有比前一季高": (15, lambda i: not (q.iloc[i] <= q.iloc[i - 3] and q.iloc[i - 3] <= q.iloc[i - 6]))}
print("[如果當初寫了停損] 用最近三個月的平均收入判斷；第一次響的月份")
def ring(start, ok): return next((M[i] for i in range(start - 1, len(M)) if not ok(i)), None)
table([[n, ring(*r) or "沒有響過", f"{len(M) - 1 - M.index(ring(*r))} 個月前" if ring(*r) else "—"] for n, r in RULES.items()], ["", "第一次響", "距離 2026-12"])
first = ring(*next(iter(RULES.values()))); rest = (rev - cost - fee - rd)[M[M.index(first) + 1]:]; print(f"[第一條響了之後] 到 2026-12 又過了 {len(rest)} 個月，貢獻合計 {wan(rest.sum())}")
