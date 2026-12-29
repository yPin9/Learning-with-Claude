"""加一條對照序列：持卡人本來就免運，降價碰不到這群人，對手退場碰得到。"""
from common import CUT, ar_fit, design, np, sim, span, split, txt

X = design()


def pair(seed, **kw):
    """（只看全台, 用持卡人當對照）各自的 40 週平均（千單）與是否套中。"""
    payers, card, real = split(seed, **kw)
    out = []
    for y, scale in ((payers + card, 1.0), (np.log(payers / card), None)):
        b, se, *_ = ar_fit(y, X)
        v, lo, hi = span(b, se)
        if scale is None:                                    # 比例的變化 → 付費者因此多幾千單
            v, lo, hi = (payers[CUT:].mean() * (1 - np.exp(-k)) for k in (v, lo, hi))
        out += [v, lo, hi]
    return out + [real]


print("[同一份雜訊，兩個世界] 40 週平均多幾千單，真值都是 +10.95")
rows = []
for name, kw in (("只有降價", {}), ("對手同週退場", dict(rival=14))):
    one = pair(6, **kw)
    rows.append([name] + [f"{one[k]:+.1f}（{one[k + 1]:+.1f}～{one[k + 2]:+.1f}）" for k in (0, 3)])
print(txt.table(rows, ["世界", "只看全台", "持卡人當對照"]))
print("[換 300 份雜訊] 平均估到（括號：95% 區間套中真值）")
rows = []
for name, kw in (("沒有別的事", {}), ("對手退場，兩群一起受惠", dict(rival=14)),
                 ("對手退場，持卡人只分到一半", dict(rival=14, card_gain=0.5)), ("沒有對手，但 5% 的持卡人退卡", dict(quit=0.05))):
    r = np.array([pair(s, **kw) for s in range(1000, 1300)])
    hit = lambda k: np.mean((r[:, k + 1] <= r[:, 6]) & (r[:, 6] <= r[:, k + 2]))
    rows.append([name] + [f"{r[:, k].mean():+.1f}（{hit(k):.0%}）" for k in (0, 3)])
print(txt.table(rows, ["情況", "只看全台", "持卡人當對照"]))
