"""四種人、兩個差、一次相除；再算順從者有卡時點幾單，和這群人自己的打平點。"""
from common import est, gap, load, movers, np, txt, world

z, d, y, df, truth = load()
h, pre = truth.hidden, df.orders_pre.to_numpy(float)
a, b = est.diff(y[z == 0], y[z == 1]), est.diff(d[z == 0], d[z == 1])
e, F = est.iv(y, d, z)
print(f"[兩個差] 寄信組比沒寄組：單數 {a.est:+.4f}（{a.lo:.3f}～{a.hi:.3f}），辦卡率 {b.est:+.4f}")
print(f"[相除] {a.est:.4f} ÷ {b.est:.4f} ＝ {a.est / b.est:.4f}；est.iv {e.est:.4f}（{e.lo:.2f}～{e.hi:.2f}），第一階段 F ＝ {F:,.0f}")

share = [d[z == 0].mean(), b.est, 1 - d[z == 1].mean()]
prof = [pre[(z == 0) & (d == 1)].mean(), movers(pre, d, z).est, pre[(z == 1) & (d == 0)].mean()]
kinds = [("總是會辦的人", h.always), ("收到信才辦（順從者）", h.complier), ("怎樣都不辦的人", ~h.always & ~h.complier)]
out = [[n, f"{100 * s:.1f}%", f"{p:.2f}", f"{100 * m.mean():.1f}%", f"{pre[m].mean():.2f}", f"{(h.y1 - h.y0)[m].mean():.2f}"]
       for (n, m), s, p in zip(kinds, share, prof)]
print("[三種人] 左邊從資料算，右邊打開工廠")
print(txt.table(out, ["", "占幾成", "前期單數", "工廠：占幾成", "前期單數", "卡的效果"]))

y1, y0, c = movers(y, d, z, 1), movers(y, d, z, 0), h.complier
print("[順從者的兩個世界]")
print(f"  有卡時 {y1.est:.2f} 單（{y1.lo:.2f}～{y1.hi:.2f}），工廠 {h.y1[c].mean():.2f}")
print(f"  沒卡時 {y0.est:.2f} 單（{y0.lo:.2f}～{y0.hi:.2f}），工廠 {h.y0[c].mean():.2f}；相減 {y1.est - y0.est:.2f}")
print(f"  這群人的打平點 (45 × {y1.est:.2f} − 129) ÷ 60 ＝ {(45 * y1.est - 129) / 60:.2f}（用工廠的 3.29 算是 0.32）")
cash = world.MARGIN * y + d * (world.CARD_FEE - world.SHIP_FEE * y)
m, per = est.iv(cash, d, z)[0], est.diff(cash[z == 0], cash[z == 1])
print(f"[換成錢，恢復原價之後的每四週] 每位順從者 {m.est:+.1f} 元（{m.lo:.1f}～{m.hi:.1f}），工廠 {129 - 45 * h.y1[c].mean() + 60 * (h.y1 - h.y0)[c].mean():+.1f}")
cost = 128 * d[z == 1].mean()
print(f"  每寄一封 {per.est:+.2f} 元（{per.lo:.2f}～{per.hi:.2f}）；首月優惠平均每封少收 {cost:.1f} 元，其中 {128 * d[z == 0].mean():.1f} 元給了本來就會辦的人")
print(f"  回本要 {cost / per.est:.1f} 個四週（假設沒有人退訂）")
