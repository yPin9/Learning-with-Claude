"""格點法：把「這家店可能是哪一種店」列成一張計數表。"""
import numpy as np

from common import A, B, P, est, posterior, stats, summary, txt

k, n = 2, 3
kinds = np.array([0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 0.70])
shops = np.array([200, 330, 250, 130, 70, 15, 5])     # 一千家店，各種遲到率各有幾家
like = 3 * kinds ** 2 * (1 - kinds)                   # 三單裡剛好兩單遲到的機率
hit = shops * like
print("[一千家新店，各送三單]")
print(txt.table([[f"{p:.0%}", s, f"{l:.4f}", f"{h:.1f}", f"{h / hit.sum():.0%}"] for p, s, l, h in zip(kinds, shops, like, hit)]
                + [["合計", shops.sum(), "", f"{hit.sum():.1f}", "100%"]], ["真正遲到率", "有幾家", "3 中 2 的機率", "會剛好 3 中 2", "占比"]))
print(f"  原本的平均 {kinds @ shops / 1000:.1%}，看到 3 中 2 之後 {kinds @ hit / hit.sum():.1%}")

prior = stats.beta(A, B).pdf(P)
w = posterior(P, prior, P ** k * (1 - P) ** (n - k))
m, lo, hi = summary(P, w)
wl, wh = est.wilson(k, n)
print(f"\n[兩萬格] 平均 {m:.1%}，中間 95% 是 {lo:.1%}～{hi:.1%}（只看這三單：66.7%，Wilson {wl:.0%}～{wh:.0%}）")
edge = np.linspace(0, 0.4, 9)
share = lambda v: [v[(P >= a) & (P < b)].sum() / v.sum() for a, b in zip(edge, edge[1:])]
print("  真正遲到率   看資料之前             看到 3 中 2 之後")
for a, b, x, y in zip(edge, edge[1:], share(prior), share(w)):
    print(f"  {a:>4.0%}～{b:<4.0%}  {txt.pad('█' * round(50 * x), 21)}  {'█' * round(50 * y)}".rstrip())
