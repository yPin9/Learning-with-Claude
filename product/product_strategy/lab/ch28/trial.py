"""試用名單怎麼選：什麼功能都沒有給，只挑「最活躍的客戶」，半年後的留存就會比較好看。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data
from pslib.fmt import pct, table

N, WAIT, R = 86, 6, 2000
c = data.customers().set_index("customer_id"); u = data.load("usage_monthly"); rng = np.random.default_rng(28)


def alive(month):
    i = data.MONTHS.index(month); a = c[(c.start_i <= i) & ~(c.churn_i <= i)]
    a = a.join(u[u.month == month].set_index("customer_id")[["weeks_published", "manager_logins"]]); a["stay"] = ~(a.churn_i <= i + WAIT)
    if a.weeks_published.isna().any(): sys.exit(f"{month} 有客戶沒有使用紀錄")
    return a


print(f"[沒有給任何新功能] 在那個月挑 {N} 家，看 {WAIT} 個月後還在的比例")
out = []
for m in ("2025-06", "2025-12", "2026-06"):
    a = alive(m); top = a.sort_values(["weeks_published", "manager_logins"], ascending=False).head(N).stay.mean()
    draw = np.array([a.stay.to_numpy()[rng.choice(len(a), N, replace=False)].mean() for _ in range(R)]); lo, hi = np.quantile(draw, [.025, .975])
    out.append([m, len(a), pct(a.stay.mean(), 0), f"{lo:.0%}–{hi:.0%}", pct(top, 0)])
table(out, ["", "當時的客戶", "全部客戶", f"隨機挑 {N} 家", "挑最活躍的"])
a = alive(data.LAST); a = a[a.segment == "連鎖"]; size = lambda s: "5–9 店" if s < 10 else "10–19 店" if s < 20 else "20 店以上"
a["size"] = a.stores.map(size); a["use"] = np.where(a.weeks_published >= 3, "用得勤", "用得少")
print(f"[連鎖 {len(a)} 家] 簽約店數 × 2026-12 發布班表的週數（3 週以上算用得勤）")
table([[s] + [int(((a["size"] == s) & (a.use == k)).sum()) for k in ("用得勤", "用得少")] for s in ("5–9 店", "10–19 店", "20 店以上")], ["", "用得勤", "用得少"])
