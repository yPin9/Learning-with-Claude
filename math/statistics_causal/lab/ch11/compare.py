"""四種做法的成績單：二十個指標，其中幾個真的有變。"""
import numpy as np

from common import est, sim, txt, two_sided

R, M, SHIFT = 4_000, 20, 3.0
g = sim.rng(4)


def verdicts(p):
    """(R, M) 的 p 值 → 四種做法各自的 (R, M) 真假表。"""
    m = p.shape[1]
    o = np.argsort(p, axis=1)
    s = np.take_along_axis(p, o, 1)
    i = np.arange(1, m + 1)
    hk = np.cumprod(s <= 0.05 / (m - i + 1), axis=1).astype(bool)
    below = s <= 0.05 * i / m
    bk = np.flip(np.maximum.accumulate(np.flip(below, 1), axis=1), 1)
    back = lambda k: np.take_along_axis(k, np.argsort(o, axis=1), 1)  # noqa: E731
    return {"不校正": p < 0.05, "Bonferroni": p <= 0.05 / m, "Holm": back(hk), "BH": back(bk)}


def play(real, rho=0.0, m=M):
    z = np.sqrt(rho) * g.normal(size=(R, 1)) + np.sqrt(1 - rho) * g.normal(size=(R, m))
    hit = np.arange(m) < real
    return hit, verdicts(two_sided(z + SHIFT * hit))


if __name__ == "__main__":
    p = two_sided(g.normal(size=(200, M)) + SHIFT * (np.arange(M) < 5))
    v = verdicts(p)
    assert all((v["Holm"][r] == (est.holm(p[r]) <= 0.05)).all() and (v["BH"][r] == (est.bh(p[r]) <= 0.05)).all() for r in range(200))
    print(f"二十個指標，真的有變的那幾個效果是 3 個標準誤（單獨看的檢定力 85%）；每種 {R:,} 次，模擬誤差 ±0.8 個百分點以內")
    rows = []
    for real, rho in ((0, 0), (3, 0), (10, 0), (3, 0.5)):
        hit, v = play(real, rho)
        for name, d in v.items():
            false, total = d[:, ~hit].sum(1), d.sum(1)
            rows.append([f"{real} 個" + ("，彼此相關 0.5" if rho else "") if name == "不校正" else "", name, f"{100 * (false > 0).mean():.0f}%", f"{100 * (false / np.maximum(total, 1)).mean():.0f}%",
                         f"{100 * d[:, hit].mean():.0f}%" if real else "—"])
    print(txt.table(rows, ["真的有變", "做法", "至少一個誤報", "宣布的裡面錯的占", "真的有變的抓到"]))
