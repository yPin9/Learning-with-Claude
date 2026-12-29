"""辦卡之前，這兩群人就不一樣了。"""
from common import SEEN, est, txt, world

df, _ = world.card_observational()
name = dict(orders_pre="辦卡前四週單數", tenure="註冊幾個月", dist="離商圈幾公里", office="常用地址是辦公室")
rows = []
for c in SEEN:
    a, b = df[c][df.card == 0].mean(), df[c][df.card == 1].mean()
    rows.append([name[c], f"{a:.2f}", f"{b:.2f}", f"{est.smd(df[c], df.card):+.2f}"])
print(txt.table(rows, ["開辦前的樣子", "未持卡", "持卡", "差幾個標準差"]))
b, a = df[df.card == 1], df[df.card == 0]
print(f"[差距的來歷] 之後差 {b.orders.mean() - a.orders.mean():.2f} 單，其中辦卡之前就差 {b.orders_pre.mean() - a.orders_pre.mean():.2f} 單")
