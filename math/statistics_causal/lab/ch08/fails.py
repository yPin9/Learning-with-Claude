"""自助法失效的四種情況。"""
import numpy as np
from scipy import stats

from common import est, sim, spend, txt

y, g = spend(), sim.rng(51)
n, M, B = 400, 1_000, 500
top, same, hit = y.max(), [], []
pop99, h99 = np.quantile(y, 0.99), []
for _ in range(M):
    x = y[g.integers(0, len(y), n)]
    d = x[g.integers(0, n, (B, n))].max(axis=1)
    same.append((d == x.max()).mean())
    hit.append(np.quantile(d, 0.975) >= top)
print(f"[一] 最大值：抽 {n} 人，{100 * np.mean(same):.0f}% 的重抽，最大值就是樣本的最大值（理論 1 − 1/e ＝ {100 * (1 - np.exp(-1)):.0f}%）")
print(f"  區間蓋到母體最大值 {top:,.0f} 元：{100 * np.mean(hit):.0f}%")

rows = []
for m in (5, 10, 20, 50):
    x = y[g.integers(0, len(y), (4_000, m))]
    lo, hi = [], []
    for part in np.array_split(x, 8):
        d = np.take_along_axis(part[None], g.integers(0, m, (1_000,) + part.shape), axis=2).mean(axis=2)
        a, b = np.quantile(d, [0.025, 0.975], axis=0)
        lo.append(a), hi.append(b)
    lo, hi = np.concatenate(lo), np.concatenate(hi)
    ok = (lo <= y.mean()) & (y.mean() <= hi)
    h = stats.t.ppf(0.975, m - 1) * x.std(axis=1, ddof=1) / np.sqrt(m)
    t = np.abs(x.mean(axis=1) - y.mean()) <= h
    rows.append([str(m), f"{100 * ok.mean():.0f}%", f"{100 * t.mean():.0f}%", f"{100 * (hi < y.mean()).mean():.0f}%"])
print("[二] 人太少：平均消費的 95% 區間")
print(txt.table(rows, ["幾人", "百分位", "t 區間", "百分位漏在太低"]))

days, R = 120, 1_000
e = g.normal(size=(R, days + 50))
w = np.zeros_like(e)
for j in range(1, days + 50):
    w[:, j] = 0.7 * w[:, j - 1] + e[:, j]  # 今天有七成像昨天
w = w[:, 50:]


def cover(block):
    """把相連的 block 天當一塊重抽。"""
    k, out = days // block, []
    for x in w:
        start = g.integers(0, days - block + 1, (400, k))
        d = x[start[:, :, None] + np.arange(block)].mean(axis=(1, 2))
        lo, hi = np.quantile(d, [0.025, 0.975])
        out.append(lo <= 0 <= hi)
    return np.mean(out)


print(f"[三] 前後相依：{days} 天的指標，每天七成像前一天")
print(txt.table([[f"{b} 天一塊" if b > 1 else "一天一天抽", f"{100 * cover(b):.0f}%"] for b in (1, 5, 15)], ["重抽單位", "命中"]))

rows = []
for a in (2.5, 1.2):
    x = (1 - g.random((600, 1_000))) ** (-1 / a)
    d = np.stack([x[:, i].mean(axis=1) for i in g.integers(0, 1_000, (400, 1_000))])
    lo, hi = np.quantile(d, [0.025, 0.975], axis=0)
    rows.append([f"{a}", f"{100 * np.mean((lo <= a / (a - 1)) & (a / (a - 1) <= hi)):.0f}%"])
print("[四] 冪律：1,000 人的平均")
print(txt.table(rows, ["指數 α", "命中"]))
