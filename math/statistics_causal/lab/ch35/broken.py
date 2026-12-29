"""安慰劑檢定準不準、看得到多小的效果，以及合成控制會出事的五種情況。"""
from common import GROW, START as S, city, gap, np, rms, sim, txt

TRUE = GROW.mean()


def table(Y):
    """25 區各做一次：（平均缺口, 上線前誤差, 上線後誤差）。"""
    return np.array([(g[S:].mean(), rms(g[:S]), rms(g[S:])) for g in (gap(Y, i)[0] for i in range(Y.shape[1]))])


def test(g):
    T = table(city(g, kind, effect))
    k = T[:, 2] / T[:, 1]
    half = T[0, 1] * np.max(np.abs(T[1:, 0] / T[1:, 1]))
    return np.mean(k >= k[0]), abs(T[0, 0] - effect * TRUE) <= half, half


print("[安慰劑檢定] p ≤ 0.04（25 區裡排第一）的比例，每格 500 座城市")
rows, cover = [], {}
for kind, title in (("alike", "和其他區同一種來歷"), ("mix", "真的是三區的混合")):
    row = [title]
    for effect in (0, 0.4, 1.0):
        r = sim.repeat(test, 500, seed=37)
        row.append(f"{np.mean(r[:, 0] < 0.041):.0%}")
        cover[title, effect] = r[:, 1].mean(), np.median(r[:, 2]) * 100
    rows.append(row)
print(txt.table(rows, ["試辦區", "沒有效果", f"每週 {0.4 * TRUE * 100:.0f} 單", f"每週 {TRUE * 100:.0f} 單"]))
for (title, effect), (c, h) in cover.items():
    if effect == 1.0:
        print(f"  範圍（自稱 96%）套中真值：{title} {c:.0%}，典型是 ±{h:.0f} 單")


def neighbours(Y): Y[S:, 1:4] -= 0.5 * GROW[:, None]        # 三個鄰區各被搶走效果的一半
def campus(Y): Y[S:, 0] += 1.5                              # 同一週，試辦區開了夜市
def promo(Y): Y[S:, 1] += 3.0                               # 權重最大的對照區自己辦了活動
def slump(Y): Y[S - 6:S, 0] -= 2.0                          # 上線前六週試辦區剛好特別差


print("[五種出事] 各 500 座城市，真值每週 " + f"{TRUE * 100:.0f} 單")
rows = []
for name, change, kind in (("照計畫", None, "mix"), ("試辦區搶走鄰區的單", neighbours, "mix"), ("試辦區同週開了夜市", campus, "mix"),
                           ("一個對照區自己辦活動", promo, "mix"), ("上線前六週剛好特別差", slump, "mix"), ("試辦區比誰都大", None, "big")):
    def once(g):
        Y = city(g, kind)
        if change:
            change(Y)
        c, _ = gap(Y)
        return c[S:].mean(), rms(c[:S])
    r = sim.repeat(once, 500, seed=38)
    rows.append([name, f"{r[:, 0].mean() * 100:+.0f}", f"{(r[:, 0].mean() - TRUE) * 100:+.0f}", f"{r[:, 1].mean():.2f}"])
print(txt.table(rows, ["情況", "平均估到", "偏掉", "上線前誤差"]))
