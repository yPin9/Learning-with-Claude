"""把 80 週的單量拆成三層，再看只有半年資料時會怎樣。"""
import numpy as np

from common import SLOPE, columns, est, txt, weekly

y, t = weekly(), np.arange(80)
print("[每週單量，千單] 80 週")
print(txt.line({"●": y}, rows=11, cols=80))
f = est.ols(y, columns(t), se="iid")
trend = f.b[1] * t
season = columns(t)[:, 2:] @ f.b[2:]
print(f"[三層] 起點 {f.b[0]:.0f}，每週 {f.b[1]:+.2f}，季節從 {season.min():+.0f} 到 {season.max():+.0f}，剩下的標準差 {f.resid.std(ddof=6):.1f}")
rows = [[f"第 {w} 週", f"{y[w]:.1f}", f"{f.b[0]:.1f}", f"{trend[w]:+.1f}", f"{season[w]:+.1f}", f"{f.resid[w]:+.1f}"] for w in (12, 38, 64, 79)]
print(txt.table(rows, ["", "單量", "起點", "趨勢", "季節", "剩下的"]))
print("[剩下的]")
print(txt.line({"·": f.resid}, rows=7, cols=80))
print(f"[每週成長多少] 真值 {SLOPE:+.2f}。每種長度 400 條，平均（晃動）")
rows = []
for n in (30, 40, 52, 80, 104, 156):
    w = np.arange(n)
    Y = np.array([weekly(n, 1000 + s) for s in range(400)]).T
    a, b = (np.linalg.lstsq(columns(w, waves=k), Y, rcond=None)[0][1] for k in (0, 2))
    rows.append([f"{n} 週", *(f"{v.mean():+.2f}（{v.std():.2f}）" for v in (a, b))])
print(txt.table(rows, ["資料長度", "只畫一條直線", "直線＋季節"]))
