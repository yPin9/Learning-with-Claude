"""四種不會變鐘形、或變得很慢的情況。"""
import numpy as np
from scipy import stats

from common import spark, txt

rows = []
for n in (250, 1_000, 5_000, 25_000):  # 精確算：把每一種可能的件數都列出來
    p, k = 0.004, np.arange(n + 1)
    pm, ph = stats.binom.pmf(k, n, p), k / n
    h = 1.96 * np.sqrt(ph * (1 - ph) / n)
    rows.append([f"{n:,}", f"{n * p:.0f}", f"{100 * pm[0]:.1f}%", f"{100 * pm[(ph - h <= p) & (p <= ph + h)].sum():.1f}%"])
print("[一] 極端比例：詐欺率 0.4%，用 p̂ ± 1.96×標準誤")
print(txt.table(rows, ["抽幾單", "預期幾件", "一件都沒有", "區間命中"]))

g = np.random.default_rng(6)
shape = lambda x, lo, hi, bins=41: spark(np.histogram(np.clip(x, lo, hi), bins, (lo, hi))[0])
print("[二] 共用衝擊：每天有一成機會是颱風天，所有人的單量一起變成六成")
for n in (100, 1_000, 100_000):
    storm = g.random(200_000) < 0.10
    m = g.poisson(0.30 * n * np.where(storm, 0.6, 1.0)) / n
    print(f"  {n:>7,} 人的平均 │{shape(m, 0.125, 0.425, 30)}│ 偏態 {stats.skew(m):+.2f}")

print("[三] 最大值：一批訂單裡最貴的那一張")
for n in (100, 1_000, 10_000):
    # n 人都不超過 x 的機率 ＝ F(x)ⁿ，所以可以直接抽最大值；每單金額是對數常態
    big = np.exp(np.log(230) + 0.55 * stats.norm.ppf(g.random(100_000) ** (1 / n)))
    print(f"  {n:>6,} 張裡最貴的 │{shape(big, *np.quantile(big, [0.001, 0.995]))}│ 偏態 {stats.skew(big):.2f}")

print("[四] 分母接近 0：0.12 單 ÷ 辦卡率的差，分子分母各有標準誤 0.02")
rows = []
for d in (0.20, 0.08, 0.03):
    r = g.normal(0.12, 0.02, 400_000) / g.normal(d, 0.02, 400_000)
    q = np.quantile(r, [0.025, 0.5, 0.975])
    rows.append([f"{100 * d:.0f} 個百分點", f"{d / 0.02:.1f}", f"{0.12 / d:.1f}", f"{q[1]:.1f}", f"{q[0]:.1f}～{q[2]:.1f}", f"{100 * (r < 0).mean():.1f}%"])
print(txt.table(rows, ["辦卡率的差", "是標準誤幾倍", "真值", "中位數", "95% 落在", "連正負號都錯"]))
