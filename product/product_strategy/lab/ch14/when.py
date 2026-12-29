"""漲價之後，什麼時候才看得到有沒有人走；以及這個客戶數能不能做價格實驗。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch09")]
import numpy as np
from scipy.stats import fisher_exact
from pslib import cohorts, data, unit
from pslib.fmt import pct, table
from one_percent import allowed

c = data.customers(); L = c[~c.churned]; m = data.mrr_matrix()[data.LAST]; snap = unit.snapshot(); rows = []
for s in data.SEGMENTS:
    g = L[L.segment == s]; w = np.where(g.billing == "月繳", 0, (g.start_month.str[5:].astype(int) - 5) % 12); v = m[g.customer_id].to_numpy()
    rows.append([s, pct((g.billing == "年繳").mean(), 0), *[pct(v[w <= t].sum() / v.sum(), 0) for t in (0, 3, 6, 9, 11)]])
print("[五月一日調牌價，舊客續約時才改] 每群有多少月費已經換成新價"); table(rows, ["", "年約", "5 月", "8 月", "11 月", "2 月", "4 月"])

g = c[(c.segment == "單店") & (c.promo == 0)]; r = cohorts.monthly_churn(g).tail(12); lam = r.start.iloc[-1] * r.rate.mean()
print(f"[平常每月就會走的單店] {lam:.0f} 家左右，去年各月 {r.lost.min()}～{r.lost.max()} 家；漲 5% 的打平點分散在一年裡，是每月多走 {allowed(snap['單店']['arpa'], '單店', .05) * r.start.iloc[-1] / 12:.0f} 家")


def power(n, p0, p1, sims=1500, seed=14):
    """兩組各 n 家，一組漲價；用 Fisher 檢定，5% 水準，幾成機會看得出來。"""
    if n < 2 or not 0 <= p0 < p1 <= 1: raise ValueError("參數不合理")
    z = np.random.default_rng(seed); a, b = z.binomial(n, p0, sims), z.binomial(n, p1, sims); memo = {}
    for x, y in zip(a, b): memo.setdefault((x, y), fisher_exact([[x, n - x], [y, n - y]])[1] < .05)
    return np.mean([memo[x, y] for x, y in zip(a, b)])


print("[把客戶隨機分兩半，一半漲價] 真的走到打平點那麼多時，看得出來的機會"); rows = []
for s, months in (("單店", 3), ("多店", 3), ("連鎖", 12), ("診所", 3)):
    g = L[L.segment == s]; q = cohorts.monthly_churn(c[(c.segment == s) & (c.promo == 0)]).tail(12); base = 1 - (1 - q.lost.sum() / q.start.sum()) ** months; n = len(g) // 2
    rows.append([s, n, f"{months} 個月", pct(base), *[pct(power(n, base, base + allowed(snap[s]["arpa"], s, u)), 0) for u in (.05, .1, .15)]])
table(rows, ["", "每組家數", "等多久", "平常會走", "漲 5%", "漲 10%", "漲 15%"])
