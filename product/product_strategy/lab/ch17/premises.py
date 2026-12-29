"""LTV 公式的四個前提：一次只換掉一個，看單店與連鎖的比值怎麼動。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data, unit
from pslib.fmt import pct, table

c = data.customers(); A = "2026-01"; m = data.mrr_matrix(); snap, cost = unit.snapshot(), unit.allocate_cac(A, data.LAST); D = 1.12 ** (1 / 12)
info = {}
for s in ("單店", "連鎖"):
    g = c[c.segment == s]; x = cohorts.monthly_churn(g); x = x[x.month >= A]; new = g[g.start_month >= A]
    land = np.mean([m.loc[i, k] for i, k in zip(new.customer_id, new.start_month)])
    info[s] = dict(g=g, lost=int(x.lost.sum()), base=int(x.start.sum()), h=x.lost.sum() / x.start.sum(), a=snap[s]["arpa"] * .85, land=land * .85, cac=cost[s])
def ltv(v, a=None, h=None, months=None, disc=False, surv=None):   # 從月初開始收：第 0 個月收第一筆
    a, h, n = a or v["a"], h or v["h"], months or 5000
    p = surv[:n] if surv is not None else (1 - h) ** np.arange(n)
    return float((a * p / (D ** np.arange(len(p)) if disc else 1)).sum())
def row(name, fn): return [name, *[f"{fn(v) / v['cac']:.1f}" for v in info.values()]]
S = {id(v): cohorts.survival(v["g"], 24)[:-1] for v in info.values()}
for v in info.values():
    if abs(ltv(v) / unit.ltv_formula(v["a"], 1, v["h"]) - 1) > .01: sys.exit("加總版和公式對不上")
print("[一次只換一個前提] LTV ÷ 完整獲客成本")
table([row("公式原樣", ltv), row("前提一 流失率固定 → 24 個月內，固定流失率", lambda v: ltv(v, months=24)), row("       同樣 24 個月，換成觀察到的存活曲線", lambda v: ltv(v, surv=S[id(v)])),
       row("前提二 看得到永遠 → 只算 36 個月", lambda v: ltv(v, months=36)), row("前提三 新客戶和現有客戶一樣 → 用新客起始月費", lambda v: ltv(v, a=v["land"])), row("前提四 錢不分早晚 → 每年折現 12%", lambda v: ltv(v, disc=True))], ["", *info])
print("[公式裡有多少錢，落在公司還沒存在過的時間] 第 37 個月以後占 LTV 的比例"); print("  " + "、".join(f"{s} {pct((1 - v['h']) ** 36, 0)}" for s, v in info.items()))
v = info["連鎖"]; print(f"[連鎖] 2026 年各月月初家數加總 {v['base']}，離開 {v['lost']} 家。如果當年離開的家數不同"); rows = []
for k in (0, 1, 2, 3):
    try: x = unit.ltv_formula(v["a"], 1, k / v["base"]); rows.append([f"{k} 家", f"{v['base'] / k / 12:.0f} 年", f"{x / 1e4:,.0f} 萬", f"{x / v['cac']:.0f}"])
    except ValueError as e: rows.append([f"{k} 家", "—", str(e), "—"])
table(rows, ["離開", "隱含壽命", "公式 LTV", "比值"])
