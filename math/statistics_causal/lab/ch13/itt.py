"""寄了信，不一定辦卡。三種比法，哪一種還保有抽籤的好處？"""
from common import est, txt, world

df, truth = world.card_invite()
h, z, d, y = truth.hidden, df.invited, df.card, df.orders
rows = [("照抽籤：寄信組 − 沒寄組", z == 0, z == 1),
        ("照實際：有卡 − 沒卡", d == 0, d == 1),
        ("只留聽話的：寄且辦 − 沒寄且沒辦", (z == 0) & (d == 0), (z == 1) & (d == 1))]
print(f"辦卡率：沒寄信 {100 * d[z == 0].mean():.1f}%、寄信 {100 * d[z == 1].mean():.1f}%")
out = []
for name, a, b in rows:
    e = est.diff(y[a], y[b])
    out.append([name, f"{a.sum():,}", f"{b.sum():,}", f"{e.est:+.2f}", f"{h.y0[b].mean() - h.y0[a].mean():+.2f}"])
print(txt.table(out, ["比法", "對照", "處理", "差距", "其中的選擇偏誤"]))
t = truth.open()
print(f"真值：寄信的平均效果 {t['ITT']:.3f}、卡對全部的人 {t['ATE']:.2f}、對持卡人 {t['ATT']:.2f}、對收到信才辦的人 {t['LATE']:.2f}")
