"""遲到率排行榜：榜首和榜尾都是小店，下個月重排就換一批。"""
import numpy as np

from common import load, sim, txt, worst

df, p = load()
k, n = df.late.to_numpy(), df.orders.to_numpy()
x = k / n
top = worst(x)
rank = np.empty(len(p), int)
rank[np.argsort(-p)] = np.arange(1, len(p) + 1)
print(f"[八百家店，單數中位數 {np.median(n):.0f}] 遲到率最高的十家")
print(txt.table([[f"#{i}", f"{n[i]} 中 {k[i]}", f"{x[i]:.0%}", f"{p[i]:.0%}", rank[i]] for i in top], ["店", "資料", "報表寫的", "真正遲到率", "真正排第幾"]))
print(f"  真正最差的十家，單數是 {sorted(n[worst(p)].tolist())}")
q = np.sort(p)[::-1]
print(f"  真正的第 10 名 {q[9]:.1%}、第 40 名 {q[39]:.1%}；50 單、遲到率 28% 的標準誤 {np.sqrt(.28 * .72 / 50):.1%}")
rows = []
for lo, hi in ((3, 9), (10, 29), (30, 99), (100, 299), (300, 10 ** 6)):
    m = (n >= lo) & (n <= hi)
    rows.append([f"{lo}～{hi}" if hi < 10 ** 6 else f"{lo} 以上", m.sum(), f"{x[m].std():.1%}", f"{p[m].std():.1%}", np.isin(np.flatnonzero(m), worst(x, 80)).sum(),
                 np.isin(np.flatnonzero(m), worst(-x, 80)).sum()])
print("[照單數分組] 遲到率的散布，以及誰上了兩端的榜\n" + txt.table(rows, ["單數", "幾家", "報表的標準差", "真正的標準差", "最差 80 家裡", "最好 80 家裡"]))
g, keep, back = sim.rng(1), [], []
for _ in range(2_000):
    y = g.binomial(n, p) / n
    keep.append(np.isin(top, worst(y)).sum())
    back.append(y[top].mean())
print(f"[同樣的店，再過一個月，2,000 次] 這十家平均只剩 {np.mean(keep):.1f} 家還在榜上；十家的平均遲到率從 {x[top].mean():.0%} 變成 {np.mean(back):.0%}")
