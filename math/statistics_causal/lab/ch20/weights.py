"""每一層的效果不同時，迴歸係數是哪一種平均？用「混淆都看得到」的那一份資料。"""
from common import SEEN, est, np, sim, txt, with_const, world


def layers(q):
    """前期單數（8 以上併一層）× 辦公室，共 18 層。回傳 層號、人數、持卡率、層內差距。"""
    s = np.minimum(q.orders_pre, 8).to_numpy() * 2 + q.office.to_numpy()
    y, d = q.orders.to_numpy(float), q.card.to_numpy(float)
    n, n1 = np.bincount(s), np.bincount(s, d)
    return s, n, n1 / n, np.bincount(s, d * y) / n1 - np.bincount(s, (1 - d) * y) / (n - n1)


def three(q):
    s, n, e, tau = layers(q)
    avg = [np.average(tau, weights=w) for w in (n, n * e, n * e * (1 - e))]
    return *avg, est.ols(q.orders, np.column_stack([q.card, est.dummies(s, drop=False)])).b[0]


q, truth = world.card_observational(confounding="observed")
s, n, e, tau = layers(q)
w = n * e * (1 - e)
print("  前期單數  地址    人數  持卡率  層內差距  占人數  占持卡人  占迴歸權重")
for k in (0, 1, 6, 7, 12, 13, 16, 17):
    print(f"  {'8+' if k > 15 else k // 2:>8}  {'公司' if k % 2 else '住家'}{n[k]:>8,}{e[k]:>8.0%}{tau[k]:>+10.2f}{n[k] / n.sum():>8.1%}{(n * e)[k] / (n * e).sum():>10.1%}{w[k] / w.sum():>12.1%}")
a = three(q)
print("[同一組層內差距，三種加權] " + "、".join(f"{k} {v:.3f}" for k, v in zip(("照人數", "照持卡人", "照 n·e·(1−e)", "迴歸（放 18 層）"), a)))
r = sim.repeat(lambda g: (lambda q, t: [*three(q)[:3], est.ols(q.orders, with_const(q.card, q[SEEN])).b[1], t["ATE"], t["ATT"]])(
    *world.card_observational(confounding="observed", seed=int(g.integers(1 << 31)))), 40, seed=20)
print("[重做 40 份資料的平均]")
names = ("照人數", "照持卡人", "照 n·e·(1−e)＝放 18 層的迴歸", "四欄直線迴歸", "真值：所有人（ATE）", "真值：持卡人（ATT）")
print("\n".join(f"  {txt.pad(k, 30)}{v:.3f}  （模擬誤差 {m:.3f}）" for k, v, m in zip(names, r.mean(0), r.std(0, ddof=1) / np.sqrt(40))))
n, e, tau = np.array([1000, 1000]), np.array([0.5, 0.9]), np.array([0.0, 1.0])
print("[兩層的反例] 每層 1,000 人，持卡率 50%、90%，效果 0、1")
print("  " + "、".join(f"{k} {np.average(tau, weights=v):.2f}" for k, v in (("所有人", n), ("持卡人", n * e), ("沒有卡的人", n * (1 - e)), ("迴歸", n * e * (1 - e)))))
