"""錄取門檻提高時，錄錯和錯過怎麼交換。能力、相關、代價都是假設。"""
import numpy as np

RUNS, N = 40000, 14
CORR = .42          # 面談分數和日後表現的相關（UX 決策力 Ch 36 引用的平均值，區間很寬）
GOOD = .5           # 走到面談的人裡，能勝任的比例


def world(corr=CORR, good=GOOD, seed=20):
    r = np.random.default_rng(seed)
    a = r.standard_normal((RUNS, N))
    s = corr * a + np.sqrt(1 - corr**2) * r.standard_normal(a.shape)
    return a > np.quantile(a, 1 - good), s


def at(cut, ok, s):
    """分數在前 cut 比例的人都算過門檻。"""
    line = np.quantile(s, 1 - cut)
    p = s >= line
    return dict(hit=(ok & p).sum() / p.sum(), bad=(~ok & p).sum(1).mean(), miss=(ok & ~p).sum(1).mean())


def best_of(ok, s, cut=1.0):
    """錄取分數最高的一位（要過門檻）。回傳：錄到勝任的、錄錯的、沒有錄到人的機率。"""
    top = s.argmax(1)
    line = np.quantile(s, 1 - cut)
    i = np.arange(len(s))
    passed = s[i, top] >= line
    good = ok[i, top]
    return (passed & good).mean(), (passed & ~good).mean(), (~passed).mean()


def by_rank(ok, s):
    """分數第 k 名的人，實際能勝任的機率。"""
    order = np.argsort(-s, 1)
    return np.take_along_axis(ok, order, 1).mean(0)


if __name__ == "__main__":
    ok, s = world()
    print(f"[過門檻的人] 14 位面談、一半能勝任、分數和表現的相關 {CORR}")
    print("  門檻         ｜過門檻的人裡能勝任的｜錄錯｜錯過")
    for cut, name in ((1, "全部都收"), (.5, "前五成"), (.3, "前三成"), (.15, "前一成五"), (.05, "前半成")):
        x = at(cut, ok, s)
        print(f"  {name:6s}｜{x['hit']:.0%}｜{x['bad']:.1f} 位｜{x['miss']:.1f} 位")
    print("[只錄一位，分數最高的] 錄到勝任的｜錄錯｜這一輪沒有人過門檻")
    for corr in (.2, .42, .6):
        o, t = world(corr)
        print(f"  相關 {corr:.2f}：" + "　".join(f"{n} {a:.0%}｜{b:.0%}｜{c:.0%}" for n, cut in (("不設門檻", 1), ("前 5% 才收", .05)) for a, b, c in [best_of(o, t, cut)]))
    print("[要多有把握才發通知] 錄錯的代價是「錯過一位能勝任的人」的幾倍 → 能勝任的機率要高於")
    print("  " + "｜".join(f"{k} 倍：{k / (1 + k):.0%}" for k in (.5, 1, 2, 3, 5)))
    r = by_rank(ok, s)
    print(f"[分數第幾名、實際能勝任的機率] 相關 {CORR}")
    print("  " + "｜".join(f"第 {k} 名 {r[k - 1]:.0%}" for k in (1, 2, 3, 4, 7, 14)))
