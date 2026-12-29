"""把一部分退訂標成「設限」，曲線會好看多少。"""
from common import at, churn, np, sim, txt

t, e, _, truth = churn()
g, rows = sim.rng(4), []
for share in (0, 0.15, 0.30, 0.50):
    hidden = (e == 1) & (g.random(len(t)) < share)
    rows.append([f"{100 * share:.0f}%", *(f"{100 * v:.0f}%" for v in at([3, 6, 12], t, np.where(hidden, 0, e))[0])])
print("[扣款失敗而停卡的人，被標成「觀察中止」]")
print(txt.table(rows, ["退訂裡有幾成這樣標", "3 個月還在", "6 個月", "12 個月"]))
