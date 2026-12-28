"""SUS：從一份問卷的十個勾選，算到兩個版本的差距與區間。資料是合成的。"""
import csv
import numpy as np
from scipy import stats

rows = list(csv.DictReader(open("data/sus.csv", encoding="utf-8")))
Q = lambda r: [int(r[f"q{k}"]) for k in range(1, 11)]
contrib = lambda q: [x - 1 if k % 2 == 0 else 5 - x for k, x in enumerate(q)]  # k 從 0 起算，所以 k 偶數是奇數題
score = lambda q: 2.5 * sum(contrib(q))

r = rows[0]
print(f"[一份問卷] {r['respondent']}")
print("  勾選    ", Q(r))
print("  換成 0–4", contrib(Q(r)), f"→ 合計 {sum(contrib(Q(r)))} × 2.5 = {score(Q(r))}")
print(f"  忘了反轉偶數題會算成 {2.5 * sum(x - 1 for x in Q(r))}")

S = {v: np.array([score(Q(r)) for r in rows if r["version"] == v]) for v in ("v1", "v2")}
wrong = {v: np.mean([2.5 * sum(x - 1 for x in Q(r)) for r in rows if r["version"] == v]) for v in S}
print("[兩個版本]")
for v, a in S.items():
    lo, hi = stats.t.interval(0.95, len(a) - 1, a.mean(), stats.sem(a))
    print(f"  {v} n={len(a)} 平均 {a.mean():.1f}，標準差 {a.std(ddof=1):.1f}，95% 區間 {lo:.1f}–{hi:.1f}（忘了反轉：{wrong[v]:.1f}）")
t = stats.ttest_ind(S["v2"], S["v1"], equal_var=False)
ci = t.confidence_interval()
print(f"  差距 {S['v2'].mean() - S['v1'].mean():.1f}，Welch 95% 區間 {ci.low:.1f}–{ci.high:.1f}，t={t.statistic:.2f}，df={t.df:.1f}，p={t.pvalue:.1e}")
rng = np.random.default_rng(18)
boot = [rng.choice(S["v2"], 20).mean() - rng.choice(S["v1"], 20).mean() for _ in range(10000)]
print("  bootstrap 95% 區間 {:.1f}–{:.1f}".format(*np.percentile(boot, [2.5, 97.5])))

print("[每一題換成 0–4 之後的平均：SUS 說得出哪裡壞嗎]")
for v in S:
    print(f"  {v}", np.round(np.mean([contrib(Q(r)) for r in rows if r["version"] == v], axis=0), 1))

print("[只找 5 個人填，平均會落在哪裡（從 v1 的 20 份重抽）]")
for n in (5, 10, 20):
    m = [rng.choice(S["v1"], n).mean() for _ in range(10000)]
    print("  {:>2} 份：95% 的時候落在 {:.0f}–{:.0f}".format(n, *np.percentile(m, [2.5, 97.5])))
