"""少掉的人如果都很糟、都很好、或和對照組一樣，結論會落在哪裡。"""
from common import lift, txt, world

df, truth = world.checkout_ab(drop=0.35)
old = df[(df.arm == 0) & (df.old_phone == 1)]
new = df[df.arm == 1]
base = df[df.arm == 0]
gone = len(old) - int((new.old_phone == 1).sum())  # 抽籤是一半一半，所以少掉的人數大約是這個差
s, rate0 = gone * old.sessions.mean(), base.orders.sum() / base.sessions.sum()
print(f"大約少了 {gone:,} 人；目前量到 {lift(df):+.2f} 個百分點")
rows = []
for name, r in (("每次結帳都失敗", 0.0), ("比舊版的舊手機低 10 個百分點", old.orders.sum() / old.sessions.sum() - .1),
                ("和舊版的舊手機一樣", old.orders.sum() / old.sessions.sum()), ("每次結帳都成功", 1.0)):
    rows.append([name, f"{100 * r:.0f}%", f"{100 * ((new.orders.sum() + s * r) / (new.sessions.sum() + s) - rate0):+.2f}"])
print(txt.table(rows, ["假設少掉的人", "成功率", "補回去之後的效果"]))
