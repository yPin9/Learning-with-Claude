"""加購還是內含：內含要加多少錢才不虧；綁在一起賣什麼時候有用、什麼時候沒用。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
from pslib import data, pricing
from pslib.fmt import pct, table
from stores import ATT, live

L = live(); rows = []
for name, g in [("標準", L[L.plan == "標準"]), ("連鎖", L[L.plan == "連鎖"]), ("入門", L[L.plan == "入門"])]:
    a = (g.now * g.att).sum(); rows.append([name, len(g), pct(g.att.mean(), 0), f"{a * ATT:,}", f"{a * ATT / (g.now * (1 - g.discount)).sum():.0f}", f"{(~g.att).sum()}"])
print("[把出勤加購放進方案，牌價要加多少才和現在收一樣多]"); table(rows, ["方案", "客戶", "現在買出勤的", "出勤月費", "每店牌價要加", "沒買卻要多付的"])


def best(values, weights):
    """一個價錢賣給所有人，收最多的那個價錢。values：每一群願意付多少。"""
    if len(values) != len(weights) or not sum(weights): raise ValueError("願付價格和店數對不起來")
    return max((p * sum(w for v, w in zip(values, weights) if v >= p), p) for p in values)


C = pricing.conjoint(); st = L.groupby("segment").now.sum(); w = [int(st[s]) for s in data.SEGMENTS]
fit = {s: pricing.wtp(pricing.mnl_fit(C[C.segment == s])[0]) for s in data.SEGMENTS}
real = [[fit[s]["含出勤"] for s in data.SEGMENTS], [fit[s]["AI 草稿"] for s in data.SEGMENTS]]; toy = [[500, 300, 300, 100], [100, 300, 300, 500]]
print("[每店願意多付多少] 聯合分析的結果，問卷裡的選擇，通常偏高"); table([[n, *[f"{v:,.0f}" for v in vs]] for n, vs in zip(("出勤", "AI 草稿"), real)], ["", *data.SEGMENTS])
rows = []
for name, (a, b), ws in [("晴班的四群，照店數", real, w), ("假想：喜好剛好相反，各 100 店", toy, [100] * 4)]:
    x, y, z = best(a, ws), best(b, ws), best([p + q for p, q in zip(a, b)], ws); rows.append([name, f"{x[0] + y[0]:,.0f}", f"{z[0]:,.0f}", f"{z[0] / (x[0] + y[0]) - 1:+.0%}"])
print("[分開賣還是綁著賣] 各自挑最好的一個價錢，每月最多收多少"); table(rows, ["", "兩個分開賣", "只賣兩個一起", "綁著賣多收"])
