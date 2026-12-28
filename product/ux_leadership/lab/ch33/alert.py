"""體驗指標可以拿來告警嗎？用 events.csv（合成，20 個工作天）看每天完成率自己會晃多少。"""
import csv
from collections import defaultdict
import numpy as np

day = defaultdict(lambda: [0, 0, 0])  # 打開、訂到、出錯
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    i = {"form_open": 0, "book_success": 1, "form_error": 2}.get(r["event"])
    if i is not None: day[r["date"]][i] += 1
X = np.array([day[d] for d in sorted(day)])
rate = X[:, 1] / X[:, 0]
n, p = X[:, 0].mean(), X[:, 1].sum() / X[:, 0].sum()
sd = (p * (1 - p) / n) ** 0.5
print(f"  平均每天 {n:.0f} 次嘗試，完成率 {p:.1%}；每天在 {rate.min():.1%}～{rate.max():.1%} 之間")
print(f"  純粹運氣造成的標準差 {100 * sd:.1f} 個百分點，實際量到 {100 * rate.std(ddof=1):.1f}")

rng = np.random.default_rng(33)
print("[告警規則] 每天看一次；誤報＝什麼事都沒發生卻響，一年以 250 個工作天計")
for name, limit, days in (("低於平常 5 個百分點", p - 0.05, 1), ("低於平常 3 個標準差", p - 3 * sd, 1), ("連續兩天低於平常 2 個標準差", p - 2 * sd, 2)):
    def low(q): return np.mean(rng.binomial(round(n), q, 400000) / round(n) < limit) ** days
    print(f"  {name}：一年誤報 {250 * low(p):.1f} 次；完成率掉 10 個百分點時，{'當天' if days == 1 else '第二天'}抓到 {low(p - 0.10):.0%}；掉 25 個百分點 {low(p - 0.25):.0%}")
