"""分層抽樣：總共都抽 1,000 人，差別在每一層抽幾個。"""
import numpy as np

from common import population, sg, sim, txt

df = population()
y = df.spend.to_numpy(float)
layer = np.digitize(df.orders_pre, [1, 3, 6])
names = ["前期 0 單", "前期 1–2 單", "前期 3–5 單", "前期 6 單以上"]
part = [y[layer == k] for k in range(4)]
W, S = np.array([len(p) for p in part]) / len(y), np.array([p.std() for p in part])
n = 1_000
prop, ney = np.round(n * W).astype(int), np.round(n * W * S / (W * S).sum()).astype(int)
print(txt.table([[names[k], f"{100 * W[k]:.0f}%", f"{part[k].mean():,.0f}", f"{S[k]:,.0f}", f"{prop[k]}", f"{ney[k]}"] for k in range(4)],
                ["層", "占母體", "平均消費", "標準差", "照人數比例抽", "照人數×標準差抽"]))


def layered(sizes, weights):
    return lambda g: [sum(weights[k] * part[k][g.integers(0, len(part[k]), sizes[k])].mean() for k in range(4))]


rows = []
within = (W * S ** 2).sum()
for name, f, formula in (("整體隨機抽", lambda g: [y[g.integers(0, len(y), n)].mean()], y.std() / np.sqrt(n)),
                         ("分層，照人數比例", layered(prop, W), np.sqrt(within / n)),
                         ("分層，照人數×標準差", layered(ney, W), (W * S).sum() / np.sqrt(n)),
                         ("同上，但忘記加權", layered(ney, ney / ney.sum()), None)):
    s = sim.score(sim.repeat(f, 6_000, seed=8)[:, 0], y.mean())
    rows.append([name, sg(s['bias']), "—" if formula is None else f"{formula:.1f}", f"{s['sd']:.1f}", f"{s['rmse']:.1f}"])
print("每列重複 6,000 次")
print(txt.table(rows, ["做法", "偏誤", "公式的標準誤", "模擬", "典型誤差"]))
print(f"[變異] 總共 {y.var():,.0f} = 組內 {within:,.0f} ＋ 組間 {y.var() - within:,.0f}")
