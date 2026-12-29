"""先扣再扣：把背景能說的部分，從「有沒有卡」和「單數」都扣掉，剩下的再比一次。"""
from common import SEEN, est, leftover, np, txt, with_const, world

df, _ = world.card_observational()
y, d, Z = df.orders.to_numpy(float), df.card.to_numpy(float), with_const(df[SEEN])
dt, yt = leftover(d, Z), leftover(y, Z)
print("  使用者  前期  卡  背景猜有卡  意外的卡  單數  背景猜單數  意外的單數")
for i in (37, 1, 17, 0, 2, 3):
    print(f"  #{i:<6}{df.orders_pre[i]:>4}{d[i]:>5.0f}{d[i] - dt[i]:>11.2f}{dt[i]:>+11.2f}{y[i]:>6.0f}{y[i] - yt[i]:>12.2f}{yt[i]:>+12.2f}")
full = est.ols(y, np.column_stack([d, Z]))
print("[同一個係數，四種算法]")
for name, v in (("全部一起放", full.b[0]), ("兩邊都扣，再求斜率", dt @ yt / (dt @ dt)), ("只扣「有卡」那一邊", dt @ y / (dt @ dt)), ("只扣「單數」那一邊", np.cov(yt, d)[0, 1] / d.var(ddof=1))):
    print(f"  {txt.pad(name, 22)}{v:.4f}")
short = est.ols(yt, dt[:, None])
print(f"  標準誤：全部一起放 {full.se[0]:.5f}、兩邊都扣 {short.se[0]:.5f}；兩邊的殘差逐人相同：{bool(np.allclose(full.resid, short.resid, atol=1e-9))}")
share = (dt[d == 1] ** 2).sum() / (dt @ dt)
print(f"[誰在決定這個係數] 持卡人占人數的 {100 * d.mean():.0f}%，占「意外的卡」平方和的 {100 * share:.0f}%")
g = d - dt
print(f"  背景猜的有卡機率：最低 {g.min():.2f}、最高 {g.max():.2f}；超過 1 的 {(g > 1).sum()} 人，低於 0 的 {(g < 0).sum():,} 人")
