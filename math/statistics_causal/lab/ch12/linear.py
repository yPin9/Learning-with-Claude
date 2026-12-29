"""線性化：把比率變成每人一個數字；和聚類標準誤是同一件事。"""
import numpy as np

from common import est, txt, world

df, _ = world.checkout_ab()
s, k, arm = df.sessions.to_numpy(float), df.orders.to_numpy(float), df.arm.to_numpy()
r0 = k[arm == 0].sum() / s[arm == 0].sum()
L = (k - r0 * s) / s.mean()                                # 每人一個數字，之後照平常的平均處理
d, t = est.diff_ratio(k[arm == 0], s[arm == 0], k[arm == 1], s[arm == 1]), est.diff(L[arm == 0], L[arm == 1])
who = np.repeat(np.arange(len(s)), s.astype(int))          # 展開成一次結帳一列
nth = np.arange(len(who)) - np.repeat(np.cumsum(s) - s, s.astype(int))
y, X = (nth < k[who]).astype(float), np.column_stack([np.ones(len(who)), arm[who]])
rows = [["比值相減，delta method", d.est, d.se], ["線性化後比平均", t.est, t.se]]
for name, kw in (("一次結帳一列，當成獨立", dict(se="iid")), ("一次結帳一列，以人聚類（Ch 23）", dict(groups=who))):
    f = est.ols(y, X, **kw).at(1)
    rows.append([name, f.est, f.se])
print(f"[成功率的差，百分點] {len(s):,} 人、{len(who):,} 次結帳")
print(txt.table([[a, f"{100 * b:+.3f}", f"{100 * c:.4f}"] for a, b, c in rows], ["", "估計", "標準誤"]))
