"""共軛的捷徑對不對：和格點、和「造很多家店再篩」對答案。--wrong 把準時的單數忘了加。"""
import sys

import numpy as np

from common import A, B, P, posterior, sim, stats, summary, txt

wrong, bad, rows = "--wrong" in sys.argv, 0, []
for k, n in ((2, 3), (0, 3), (20, 48), (200, 300), (2_000, 3_000)):
    a, b = A + k, B + (0 if wrong else n - k)
    ll = k * np.log(P) + (n - k) * np.log1p(-P)  # 取 log 再扣掉最大值，免得三千單時連乘變成 0
    m, lo, hi = summary(P, posterior(P, stats.beta(A, B).pdf(P), np.exp(ll - ll.max())))
    exact = (a / (a + b), *stats.beta(a, b).ppf([0.025, 0.975]))
    ok = max(abs(x - y) for x, y in zip((m, lo, hi), exact)) < 2e-4
    bad += not ok
    rows.append([f"{n:,} 中 {k:,}", f"{k / n:.1%}", f"Beta({a:,}, {b:,})", f"{exact[0]:.1%}", f"{exact[1]:.1%}～{exact[2]:.1%}", f"{m:.1%}",
                 f"{n / (n + A + B):.0%}", "ok" if ok else "不合"])
print(f"[先驗 Beta({A}, {B})，平均 {A / (A + B):.1%}]")
print(txt.table(rows, ["資料", "店家自己", "後驗", "平均", "中間 95%", "格點平均", "資料占幾成", ""]))

if wrong:
    sys.exit(bad > 0)
g, R = sim.rng(26), 2_000_000
for name, p in (("從 Beta(4, 26) 抽", g.beta(A, B, R)), ("換一種形狀：對數勝算是常態", 1 / (1 + np.exp(2 - np.hypot(0.35, 0.45) * g.normal(size=R))))):
    s = p[g.binomial(3, p) == 2]
    print(f"[造兩百萬家店，留下 3 中 2 的] {name}：{len(s):,} 家，真正遲到率平均 {s.mean():.1%}，中間 95% 是 {np.quantile(s, .025):.1%}～{np.quantile(s, .975):.1%}")
sys.exit(bad > 0)
