"""以單分組：量到什麼，真相是什麼，原因在哪個時段。"""
import numpy as np
from common import CLOCK, city, run, sim, truth, txt, wmean, world

df, answer = world.dispatch()
n1, n0 = df.orders_new, df.orders - df.orders_new
print(f"[以單分組] 新法 {n1.sum():,} 單、舊法 {n0.sum():,} 單")
print(f"  平均送達：新法 {wmean(df.minutes_new, n1):.1f} 分、舊法 {wmean(df.minutes_old, n0):.1f} 分，差 {wmean(df.minutes_new, n1) - wmean(df.minutes_old, n0):+.2f}")
o = answer.open()
print(f"[打開答案] 全部用新法 {o['all_new']:.1f} 分、全部用舊法 {o['all_old']:.1f} 分，差 {o['total_effect']:+.1f}")

town = city(11)
d, g, rows = town[0], np.random.default_rng(17), []
for p in (0, .1, .5, .9, 1):
    m = g.binomial(d, p)
    old, new = run(town, m)
    a, b = (wmean(old, d - m) if p < 1 else np.nan), (wmean(new, m) if p > 0 else np.nan)
    rows.append([f"{100 * p:.0f}%", "—" if p == 1 else f"{a:.1f}", "—" if p == 0 else f"{b:.1f}", "—" if p in (0, 1) else f"{b - a:+.1f}"])
print("[改變放量比例] 同一批需求，新法的訂單占幾成")
print(txt.table(rows, ["新法占比", "舊法訂單（分）", "新法訂單（分）", "兩組相減"]))

old, new = run(town, 0 * d)[0].mean(0), run(town, d)[1].mean(0)
print("[同一個時刻，兩個世界] 平均送達分鐘；o＝全部舊法，n＝全部新法")
print(txt.line({"o": np.repeat(old, 2), "n": np.repeat(new, 2)}, rows=9, cols=48, fmt="{:>4.0f}"))
print("      10:00       13:00       16:00       19:00       22:00")
