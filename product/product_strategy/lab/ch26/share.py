"""分潤的四種算法：夥伴拿多少、我們剩多少、夥伴會去找誰。最後看市集那一邊的開發者划不划算。"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "ch07")]
import numpy as np
from pslib import cohorts, data, unit
from pslib.fmt import table
from stores import live as now_stores

c = data.customers(); e = data.load("mrr_events"); new = e[e.type == "new"].set_index("customer_id").mrr_delta; g = c[(c.start_month >= "2026-01") & (c.promo == 0)]
land = {s: float(new.reindex(g.customer_id[g.segment == s]).mean()) for s in data.SEGMENTS}; S = {s: cohorts.survival(c[(c.segment == s) & (c.promo == 0)], 24)[:-1] for s in data.SEGMENTS}
PLANS = {"一次付一個月月費": lambda t: 1.0 * (t == 0), "前 12 個月抽 20%": lambda t: .2 * (t < 12), "一直抽 20%": lambda t: .2 + 0 * t, "一直抽 40%": lambda t: .4 + 0 * t}; t = np.arange(24)
print("[夥伴帶來一家客戶，24 個月裡拿到多少] 起始月費用 2026 年新客平均（不含開年半價），會中途離開，不折現；元"); rows = []
for name, f in PLANS.items(): rows.append([name, *[f"{(S[s] * land[s] * f(t)).sum():,.0f}" for s in data.SEGMENTS], *[f"{(S[s] * land[s] * f(t)).sum() / (S[s] * unit.margin(land[s], s)).sum():.0%}" for s in ("單店", "連鎖")]])
table(rows, ["", *data.SEGMENTS, "占單店貢獻", "占連鎖貢獻"])
r = {name: (S["單店"] * land["單店"] * f(t)).sum() / (S["診所"] * land["單店"] * f(t)).sum() for name, f in PLANS.items()}; print("[夥伴在不在乎客戶留多久] 月費一樣、一家照單店流失、一家照診所流失，前者拿到後者的：" + "、".join(f"{k} {v:.0%}" for k, v in r.items()))
m = data.mrr_matrix()[data.LAST]; live = int((m > 0).sum()); STORES = int(now_stores().now.sum()); FEE, ADOPT, CUT, PAY = 100, .05, .15, 1_240_000 / 12      # 都是假設；工程師的錢取自 Ch 23
def need(fee=FEE, adopt=ADOPT): return PAY / (STORES / live * fee * adopt * (1 - CUT))
if ADOPT <= 0: sys.exit("沒有人裝，就沒有打平點")
print(f"[開發者的帳] 外掛每店每月 {FEE} 元、{ADOPT:.0%} 的客戶會裝、平台抽 {CUT:.0%}：現在 {live} 家客戶，一個月收 {live * STORES / live * FEE * ADOPT * (1 - CUT):,.0f} 元；養一位工程師每月約 {PAY:,.0f} 元")
print(f"  要 {need():,.0f} 家客戶才打平，是現在的 {need() / live:.0f} 倍；就算四分之一的客戶都裝，也要 {need(adopt=.25):,.0f} 家")
