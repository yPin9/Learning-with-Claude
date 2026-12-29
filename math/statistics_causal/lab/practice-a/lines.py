"""交件之後再看：封頂線由誰決定，會不會影響誤報。兩組來自同一群人，沒有任何效果。"""
import numpy as np

from factory import history, txt

y, n, R = history(), 5_000, 3_000
P95 = np.quantile(y, 0.95)
pick = {
    "上一季就定好 1,157": lambda a, b: (P95, P95),
    "兩組合起來算一條 P95": lambda a, b: (np.quantile(np.r_[a, b], 0.95),) * 2,
    "兩組各算自己的 P95": lambda a, b: (np.quantile(a, 0.95), np.quantile(b, 0.95)),
}
rows = []
for k, f in pick.items():
    g, out = np.random.default_rng(1), []
    for _ in range(R):
        a, b = y[g.integers(0, len(y), n)], y[g.integers(0, len(y), n)]
        ca, cb = f(a, b)
        a, b = np.minimum(a, ca), np.minimum(b, cb)
        out.append((b.mean() - a.mean(), np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / n)))
    d, se = np.array(out).T
    rows.append([k, f"{se.mean():.1f}", f"{d.std():.1f}", f"{100 * np.mean(np.abs(d) > 1.96 * se):.0f}%"])
print(f"每組 {n:,} 人，重做 {R:,} 次")
print(txt.table(rows, ["封頂線怎麼來", "公式說的標準誤", "實際的晃動", "沒效果卻喊有差"]))
