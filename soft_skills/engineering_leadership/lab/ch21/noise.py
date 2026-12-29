"""用變更數看一個人的上手，看得準嗎？每 28 天的件數用卜瓦松分布模擬，速度都是假設。"""
import numpy as np

RUNS = 200_000
FULL = 6                            # 上手之後每 28 天平均送出幾個


def compare(faster, months, seed=21):
    """甲真的比乙快 faster 倍；前 months 個月的件數，甲多、一樣、乙多的機率。"""
    r = np.random.default_rng(seed)
    a, b = r.poisson(FULL * faster * months, RUNS), r.poisson(FULL * months, RUNS)
    return (a > b).mean(), (a == b).mean(), (a < b).mean()


def looks_like_ramp(weeks, seed=22):
    """weeks 週直線爬到滿速（0＝第一天就滿速）；第三個月比第一個月多五成以上的機率。"""
    r = np.random.default_rng(seed)
    level = [1.0 if weeks == 0 else min(1, (4 * k + 2) / weeks) for k in range(3)]
    n = [r.poisson(FULL * x, RUNS) for x in level]
    return (n[2] >= 1.5 * np.maximum(n[0], 1)).mean()


if __name__ == "__main__":
    print(f"[比兩位新人] 滿速是每 28 天 {FULL} 個；甲真的比較快，件數看得出來嗎")
    for f in (1.0, 1.3, 1.6):
        for m in (1, 3):
            a, t, b = compare(f, m)
            print(f"  甲快 {f - 1:.0%}、看 {m} 個月：甲多 {a:.0%}｜一樣 {t:.0%}｜乙多 {b:.0%}")
    print("[看一位新人有沒有在爬升] 第三個月比第一個月多五成以上的機率")
    for w, name in ((0, "其實沒有爬升"), (8, "8 週爬到滿速"), (16, "16 週爬到滿速")):
        print(f"  {name}：{looks_like_ramp(w):.0%}")
