"""邀請信：隨機寄的，和依賴程度無關。把它放進迴歸，偏誤變大還是變小？"""
from common import SEEN, est, np, sim, txt, with_const, world


def both(seed, n=60_000):
    df, t = world.card_invite(n, seed=seed)
    f = lambda extra: est.ols(df.orders, with_const(df.card, *[df[c] for c in [*SEEN, *extra]])).at(1)
    return f([]), f(["invited"]), t


a, b, t = both(2)
print(f"  控制四欄背景    {a.est:+.2f}（{a.lo:.2f}～{a.hi:.2f}），標準誤 {a.se:.4f}")
print(f"  ＋有沒有收到信  {b.est:+.2f}（{b.lo:.2f}～{b.hi:.2f}），標準誤 {b.se:.4f}")
print(f"  工廠真值：ATE {t["ATE"]:.2f}、ATT {t["ATT"]:.2f}、收到信才辦的人 {t["LATE"]:.2f}")
d = np.array([(q[1].est - q[0].est) for q in (both(2900 + s) for s in range(40))])
print(f"  換 40 份資料：放進邀請信之後係數平均變動 {d.mean():+.3f}（每份的晃動 {d.std(ddof=1):.3f}），{(d > 0).sum()} 份變得更大")
print("[公式] X ＝ a·Z ＋ U ＋ 雜訊，Y ＝ U ＋ 雜訊，X 對 Y 完全沒有效果")
g, rows = np.random.default_rng(291), []
for k in (0.5, 1, 2, 4):
    z, u, e, r = g.normal(size=(4, 400_000))
    x, y = k * z + u + e, u + r
    rows.append([f"{k}", f"{1 / (k * k + 2):.3f}", f"{est.ols(y, with_const(x)).b[1]:.3f}", f"{1 / 2:.3f}", f"{est.ols(y, with_const(x, z)).b[1]:.3f}"])
print(txt.table(rows, ["推力 a", "不放 Z：公式", "模擬", "放 Z：公式", "模擬"]))
