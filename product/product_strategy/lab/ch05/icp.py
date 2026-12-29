"""把理想客戶輪廓寫成規則，看它留下誰、把誰擋在門外。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data
from pslib.fmt import pct, table, wan

c = data.customers().set_index("customer_id"); m = data.mrr_matrix()[data.LAST]; live = m > 0; doc = c.industry == "診所"
RULES = {"5 店以上（非診所）": ~doc & (c.stores >= 5), "10 店以上（非診所）": ~doc & (c.stores >= 10), "診所": doc, "2 店以上，或診所": doc | (c.stores >= 2), "所有輪班的店家": c.stores >= 1}
rows = []
for name, hit in RULES.items():
    if not hit.any(): sys.exit(f"規則「{name}」沒有任何客戶符合")
    out = live & ~hit; n26 = hit & (c.start_month >= "2026-01")
    rows.append([name, int((live & hit).sum()), pct(m[live & hit].sum() / m.sum(), 0), pct(cohorts.survival(c[hit], 12)[12], 0), int(n26.sum()), int(out.sum()), wan(m[out].sum()), int((out & (c.age >= 12)).sum())])
table(rows, ["輪廓", "現有符合", "占 MRR", "滿 12 月還在", "2026 新客", "門外", "門外月費", "門外且用滿一年"])
