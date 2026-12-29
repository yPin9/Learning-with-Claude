"""負向對照：卡不可能影響辦卡之前的單數。如果「有效果」，漏掉的東西就露餡了。"""
from common import SEEN, est, np, sim, txt, with_const, world


def earlier(df, truth, seed):
    """向資料組要來的一欄：前期之前那四週的單數。和前期一樣，由沒有卡時的期望單數產生。"""
    return np.random.default_rng(seed).poisson(truth.hidden.lam)


def both(n, conf, seed):
    df, truth = world.card_observational(n, conf, seed=seed)
    X = with_const(df.card, *[df[c] for c in SEEN])
    return est.ols(df.orders, X).at(1), est.ols(earlier(df, truth, seed + 1), X).at(1), truth["ATT"]


f = lambda q: f"{q.est:+.2f}（{q.lo:.2f}～{q.hi:.2f}）"
rows = []
for name, conf in [("圖甲：理由都有記錄", "observed"), ("圖乙：依賴程度沒記錄", "hidden")]:
    now, old, att = both(60_000, conf, 1)
    rows.append([name, f(now), f(old), f"{now.est - old.est:+.2f}", f"{att:.2f}"])
print(txt.table(rows, ["", "卡對這期單數", "卡對更早的單數", "相減", "真值 ATT"]))
R = 300
rows = []
for name, conf in [("圖甲", "observed"), ("圖乙", "hidden")]:
    r = sim.repeat(lambda g: [q.lo > 0 or q.hi < 0 for q in both(4_000, conf, int(g.integers(1 << 30)))[1:2]], R, seed=371)
    hit, err = sim.rate(r[:, 0])
    rows.append([name, f"{100 * hit:.0f}% ± {100 * err:.0f}"])
print(f"[{R} 份資料，每份 4,000 人]\n" + txt.table(rows, ["", "負向對照響起"]))
