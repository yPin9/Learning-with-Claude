"""被要求只給一個數字：先問這個數字拿去做什麼。以及：保守的數字加起來會怎樣。"""
import numpy as np
from scipy import stats
from common import EVEN, TRIES, net, result, sim, txt

d = result()[2]
e, s = 100 * d.est, 100 * d.se
keep = 1 / (1 + s ** 2)                      # Ch 26：過去的改版大致是 N(0, 1²)
mid, sd = keep * e, np.sqrt(keep) * s
print(f"[先打折] 實驗說 {e:.2f}，照過去改版的經驗收縮後 {mid:.2f}，標準差 {sd:.2f}；超過打平點的機率 {100 * (1 - stats.norm.cdf((EVEN - mid) / sd)):.0f}%")
g = sim.rng(41)
true = g.normal(mid, sd, 400_000)
cand = np.linspace(mid - 4 * sd, mid + 4 * sd, 1_601)
rows = []
for use, over, under in (("寫進年報的承諾", 9, 1), ("編進預算", 1, 1), ("估客服與機房要加多少", 1, 9)):
    q = under / (over + under)
    cost = [np.mean(np.where(true < c, over * (c - true), under * (true - c))) for c in cand[::20]]
    c = mid + sd * stats.norm.ppf(q)
    rows.append([use, f"{over}:{under}", f"P{100 * q:.0f}", f"{c:.2f}", f"{TRIES * c / 1e6:.0f}", f"{float(net(c)):+,.0f}", f"{cand[::20][int(np.argmin(cost))]:.2f}"])
print(txt.table(rows, ["拿去做什麼", "講太高:講太低的代價", "該報", "百分點", "一年多幾萬單", "一年淨利（萬元）", "模擬的最佳百分點"]))
z, R = 0.8416, 400_000
print(f"[四個團隊各報一個「八成做得到」的數字，財務長加總] 每個團隊的目標 100、標準差 20；模擬 {R:,} 年")
rows = []
for rho in (0.0, 0.3, 1.0):
    x = 100 + 20 * (np.sqrt(rho) * g.normal(size=(R, 1)) + np.sqrt(1 - rho) * g.normal(size=(R, 4)))
    each, sdsum = 100 - z * 20, 20 * np.sqrt(4 + 12 * rho)
    rows.append([f"{rho:.1f}", f"{100 * (x >= each).all(1).mean():.0f}%", f"{4 * each:.0f}", f"{100 * (x.sum(1) >= 4 * each).mean():.0f}%", f"{100 * stats.norm.cdf(4 * z * 20 / sdsum):.0f}%", f"{400 - z * sdsum:.0f}"])
print(txt.table(rows, ["四隊一起出事的程度 ρ", "四隊全部達成", "加總", "總數達成（模擬）", "公式", "總數真正的八成"]))
