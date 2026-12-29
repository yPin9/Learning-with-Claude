"""同樣的前四週，不同的後半年：券還有一條不經過習慣的路。"""
from common import est, slope, txt, world

rows = []
for leak in (0.0, -0.03):
    df, truth = world.coupon_longterm(leak=leak)
    a, b = df[df.arm == 0], df[df.arm == 1]
    s, _ = slope(a.late, a.habit, a.orders_pre)
    h, late = est.diff(a.habit, b.habit), est.diff(a.late, b.late)
    rows.append([f"{leak:+.2f}" if leak else "0", f"{est.diff(a.early, b.early).est:+.2f}", f"{h.est:+.2f}", f"{s * h.est:+.2f}",
                 f"{late.est:+.2f}（{late.lo:+.2f}～{late.hi:+.2f}）", f"{truth['late']:+.2f}"])
print("[第 5 週起，每週少願意付原價多少單]")
print(txt.table(rows, ["旁路", "前四週多幾單", "習慣多幾天", "代理指數預測", "第 5～26 週實際", "真值"]))
