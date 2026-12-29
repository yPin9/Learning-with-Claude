"""預測失敗之後：補救的說法也要推得出新的預測。再算上手做到最好的天花板。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); u = data.load("usage_monthly").sort_values("month").groupby("customer_id").head(1).set_index("customer_id")
c["first"] = c.customer_id.map(u.weeks_published); one = c[(c.segment == "單店") & (c.promo == 0)]
rows = []
for name, g in [("0–1 週", one[one["first"] <= 1]), ("2 週", one[one["first"] == 2]), ("3–4 週", one[one["first"] >= 3]), ("全部", one)]:
    s = cohorts.survival(g, 12); rows.append([name, len(g), pct(len(g) / len(one), 0), pct(s[3], 0), pct(s[12], 0)])
print("[單店，不含開年半價，依第一個月發布了幾週班表]"); table(rows, ["第一個月", "家數", "占比", "滿 3 月還在", "滿 12 月還在"])
best = cohorts.survival(one[one["first"] >= 3], 12)
print(f"[補救的說法] 「上手的傷害要半年後才看得到」→ 那麼上手成功的店，一年後應該幾乎都在（至少 90%）")
print(f"  量到：{pct(best[12], 0)}，其中第 4 到第 12 個月走掉 {pct(best[3] - best[12], 0)} → {'成立' if best[12] >= .9 else '不成立'}")
v = data.customers(); v = v[v.segment == "診所"]
print(f"[天花板] 就算每一家都變得像 3–4 週那一群，單店滿 12 月也只到 {pct(best[12], 0)}；診所現在是 {pct(cohorts.survival(v, 12)[12], 0)}")
