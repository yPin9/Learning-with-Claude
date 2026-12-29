"""TWFE 替每一格真正的效果配了多少權重？有上線的 99 格（批×週），畫成一列一批。"""
from common import N, NAMES, ON, SHARE, START, WEEK, by_cohort, np, panel, twfe, txt, weights

Y, who, effect, *_ = panel()
real, W = by_cohort(effect, who), weights(twfe)
rows = []
for g in range(3):
    for a, b in ((16, 27), (28, 39), (40, 60)):
        c = (WEEK >= a) & (WEEK <= b)
        if ON[g, c].all():
            rows.append([f"{NAMES[g]}，第 {a}–{b} 週", f"{real[g, c].mean():+.1f}", f"{SHARE[g, c].sum():.1%}", f"{W[g, c].sum():+.1%}"])
print(txt.table(rows, ["上線中的格子", "真正的效果", "人人一票的權重", "TWFE 的權重"]))
print(f"  權重是負的：{(W[ON] < 0).sum()} 格／{ON.sum()} 格，合計 {W[ON][W[ON] < 0].sum():+.1%}；全部加起來 {W[ON].sum():.0%}")
print(f"  用真正的效果去乘：人人一票 {(SHARE * real).sum():+.1f}，TWFE {(W * real).sum():+.1f}（沒有任何雜訊，也完全平行）")
