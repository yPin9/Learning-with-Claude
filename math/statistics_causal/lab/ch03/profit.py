"""把期望值與變異數用在免運卡的利潤上。"""
import numpy as np

from common import card_profit, txt, world

F, S, M = world.CARD_FEE, world.SHIP_FEE, world.MARGIN
y0, y1, z = card_profit()
d = y1 - y0
print(f"[期望值] {F} − {S}×{y1.mean():.3f} ＋ {M}×{d.mean():.3f} = {F - S * y1.mean() + M * d.mean():.1f}；逐人算完再平均 {z.mean():.1f}")
print("[分布] 每位持卡人每四週替公司賺多少（NT$）")
print(txt.hist(z, bins=16, lo=-600, hi=200, fmt="{:>6.0f}", mark={"平均": z.mean(), "中位數": np.median(z)}))
s = np.sort(z)
k = len(z) // 10
print(f"賺錢的占 {100 * (z > 0).mean():.0f}%；中位數 {np.median(z):+.0f}、平均 {z.mean():+.0f}、標準差 {z.std():.0f}")
print(f"虧最多的一成合計 {s[:k].sum():+,.0f}，其餘九成合計 {s[k:].sum():+,.0f}，全部 {z.sum():+,.0f}")
c = np.cov(y1, d, ddof=0)
own, cross = S ** 2 * c[0, 0] + M ** 2 * c[1, 1], 2 * (-S) * M * c[0, 1]
print(f"[變異數] 各自的 {own:,.0f}，交叉項 {cross:+,.0f}，合計 {own + cross:,.0f}")
print(f"  標準差：忘記交叉項 {np.sqrt(own):.1f}，加上交叉項 {np.sqrt(own + cross):.1f}，逐人算 {z.std():.1f}")
print("[免運上限] 每四週最多免幾單；假設大家的點單行為不變")
rows = []
for cap in (3, 4, 5, 6, 8):
    plug, true = min(y1.mean(), cap), np.minimum(y1, cap).mean()
    rows.append([f"{cap} 單", f"{plug:.2f}", f"{F - S * plug + M * d.mean():+.0f}", f"{true:.2f}", f"{F - S * true + M * d.mean():+.0f}"])
print(txt.table(rows, ["上限", "把平均代進去：免幾單", "NT$", "逐人算再平均：免幾單", "NT$"]))
