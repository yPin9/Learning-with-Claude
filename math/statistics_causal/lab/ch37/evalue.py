"""E-value：用風險比問同一個問題。先暴力驗證公式，再算免運卡。"""
from common import SEEN, est, np, txt, with_const, world

g = np.random.default_rng(37)
p1, p0, base = g.random(400_000), g.random(400_000), g.uniform(0.01, 0.3, 400_000)  # 二元的混淆：在有卡／沒卡裡的比例，以及沒有它時的機率
up = g.uniform(1, 3.3, 400_000)                                                     # 有它時機率變幾倍
fake = (1 + p1 * (up - 1)) / (1 + p0 * (up - 1))                                    # 卡沒有效果，看起來的風險比
a = p1 / p0                                                                         # 混淆在有卡的人裡，是沒卡的幾倍
top = a * up / (a + up - 1)
k = fake > 1
print(f"[40 萬個隨機的混淆] 看起來的風險比超過上限的有 {int((fake[k] > top[k] + 1e-9).sum())} 個；最貼近上限的達到 {100 * (fake[k] / top[k]).max():.2f}%")
df, _ = world.card_observational(confounding="hidden")
rows = []
for m in (1, 3, 5):
    hit = (df.orders >= m).to_numpy()
    # 風險比要在背景相同的人之間算：模型預測每個人有卡、沒卡的機率，再平均
    X = with_const(df.card, np.log1p(df.orders_pre), *[df[c] for c in SEEN[1:]])
    f = est.logit(hit, X)
    at = lambda d: (1 / (1 + np.exp(-np.column_stack([X[:, :1], np.full(len(X), d), X[:, 2:]]) @ f.b))).mean()
    p = at(1), at(0)
    rr = p[0] / p[1]
    rows.append([f"至少 {m} 單", f"{100 * p[1]:.0f}%", f"{100 * p[0]:.0f}%", f"{rr:.2f}", f"{est.e_value(rr):.2f}"])
print(txt.table(rows, ["結果", "沒有卡", "有卡", "風險比", "E-value"]))
