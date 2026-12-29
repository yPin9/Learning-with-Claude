"""只看一部分的人，等於控制那個篩選條件。"""
from common import effect, np, txt, world

df, truth = world.card_observational(confounding="observed")
gain = (truth.hidden.y1 - truth.hidden.y0).to_numpy()
rows = []
for name, m in [("全部", np.ones(len(df), bool)), ("前期點過 3 單以上", df.orders_pre >= 3), ("有客服單", df.ticket == 1), ("這期有點過單", df.orders >= 1), ("活躍（開 App 10 次以上）", df.app_opens >= 10)]:
    m = np.asarray(m)
    e = effect(df, rows=m).at(1)
    rows.append([name, f"{m.sum():,}", f"{100 * df.card[m].mean():.0f}%", f"{e.est:+.2f}（{e.lo:+.2f}～{e.hi:+.2f}）", f"{gain[m].mean():.2f}"])
print(txt.table(rows, ["只看哪些人", "人數", "持卡率", "控制四欄後的係數", "這群人真正的平均效果"]))
