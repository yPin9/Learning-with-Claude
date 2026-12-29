"""本章共用：母體、自己寫的自助法、四種做區間的方式（矩陣版，一次算很多份樣本）。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def control():
    df, _ = world.checkout_ab()
    return df[df.arm == 0]


def spend():
    """一頁結帳對照組：每人兩週消費（NT$）。"""
    return control().spend.to_numpy(float)


def boot(x, stat, reps, g):
    """自助法本體：從樣本裡有放回地抽一樣多人，算一次，重複 reps 次。"""
    out = np.empty(reps)
    for b in range(reps):
        out[b] = stat(x[g.integers(0, len(x), len(x))])
    return out


def four(x, stat, reps, g):
    """x 是 (樣本數, n) 的矩陣。回傳四種 95% 區間：{名稱: (下界, 上界)}。stat 要接受 axis=-1。"""
    m, n = x.shape
    z = stats.norm.ppf(0.975)
    that = stat(x, axis=-1)
    idx = g.integers(0, n, (reps, m, n))
    d = stat(np.take_along_axis(x[None], idx, axis=2), axis=-1)  # (reps, m)
    lo, hi = np.quantile(d, [0.025, 0.975], axis=0)
    se = d.std(axis=0, ddof=1)
    # BCa：z0 量「重抽的中心偏了多少」，a 量「標準誤會不會跟著真值變」（留一法的偏態）
    z0 = stats.norm.ppf(np.clip(((d < that).mean(axis=0) + (d <= that).mean(axis=0)) / 2, 1 / reps, 1 - 1 / reps))
    keep = ~np.eye(n, dtype=bool)
    jack = np.stack([stat(x[:, keep[i]], axis=-1) for i in range(n)])  # (n, m)
    u = jack.mean(axis=0) - jack
    v = (u ** 2).sum(axis=0)
    a = np.where(v > 0, (u ** 3).sum(axis=0) / (6 * np.where(v > 0, v, 1) ** 1.5), 0)
    q = [stats.norm.cdf(z0 + (z0 + s) / (1 - a * (z0 + s))) for s in (-z, z)]
    srt = np.sort(d, axis=0)
    pick = lambda p: np.take_along_axis(srt, np.clip((p * reps).astype(int), 0, reps - 1)[None], axis=0)[0]  # noqa: E731
    return {"標準誤 ±1.96": (that - z * se, that + z * se), "百分位": (lo, hi), "基本": (2 * that - hi, 2 * that - lo), "BCa": (pick(q[0]), pick(q[1]))}
