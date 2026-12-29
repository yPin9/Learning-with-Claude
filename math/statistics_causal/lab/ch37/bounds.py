"""界限法：不猜漏掉什麼，先問資料本身能排除多少，再一條一條加假設。"""
from common import np, txt, world

df, truth = world.card_observational(confounding="hidden")
t = df.card.to_numpy() == 1
y = (df.orders >= 3).to_numpy(float)           # 這四週點了 3 單以上
gain = ((truth.hidden.y1 >= 3).astype(float) - (truth.hidden.y0 >= 3)).to_numpy()
a, b = y[t].mean(), y[~t].mean()
rows = [["什麼都不假設", 0.0, 1.0], ["再加：卡不會讓人少點", 0.0, a], ["再加：持卡人本來就不會比較少點", b, a]]
print(f"  持卡人有 {100 * a:.1f}% 點了 3 單以上，沒有卡的人 {100 * b:.1f}%")
print(txt.table([[n, f"{100 * lo:.1f}%～{100 * hi:.1f}%", f"{100 * (a - hi):+.1f}～{100 * (a - lo):+.1f}"] for n, lo, hi in rows], ["假設", "持卡人沒有卡時的比例", "卡的效果（百分點）"]))
print(f"  真值（打開工廠）{100 * gain[t].mean():+.1f}")
