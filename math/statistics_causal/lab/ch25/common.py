"""本章共用：退訂資料、讀曲線、受限平均，以及自己寫的 Cox（兩組，分組可以中途改變）。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

NEVER = 1e9


def churn(seed=8):
    """回傳 (看到幾個月, 退了沒, 是不是首月 1 元進來的, 封著的答案)。"""
    df, truth = world.card_churn(seed=seed)
    return df.months_seen.to_numpy(), df.cancelled.to_numpy(), df.invite.to_numpy(), truth


def at(months, t, e):
    """Kaplan–Meier 在指定月份的 (存活率, 標準誤)。"""
    times, s, se = est.km(t, e)
    i = np.searchsorted(times, months, "right") - 1
    return np.where(i < 0, 1.0, s[i]), np.where(i < 0, 0.0, se[i])


def median(t, e):
    times, s, _ = est.km(t, e)
    return times[np.argmax(s <= 0.5)] if (s <= 0.5).any() else np.nan


def rmst(t, e, limit):
    """前 limit 個月平均訂了幾個月 ＝ 存活曲線下的面積。回傳 (面積, 標準誤)。"""
    times, s, _ = est.km(t, e)
    k = times < limit
    times, s = times[k], s[k]
    width = np.diff(np.r_[0, times, limit])
    after = np.cumsum((width[1:] * s)[::-1])[::-1]           # 每次退訂之後還剩多少面積
    n = len(t) - np.searchsorted(np.sort(t), times, "left")
    d = np.bincount(np.searchsorted(times, t[(e == 1) & (t < limit)]), minlength=len(times))
    return width @ np.r_[1, s], np.sqrt(np.sum(after ** 2 * d / (n * np.maximum(n - d, 1))))


def risk_counts(t, e, since):
    """每一次退訂的當下：在場的人有幾個在組內 (n1)、組外 (n0)，退的那位在不在組內 (d1)。
    since 是每個人從第幾個月起算進這一組；從頭就在填 −1，永遠不在填 NEVER。"""
    when, late = t[e == 1], np.sort(t)
    n = len(t) - np.searchsorted(late, when, "left")
    ever = since < t                                         # 真的走到分組改變那一刻的人
    n1 = np.searchsorted(np.sort(since[ever]), when, "left") - np.searchsorted(np.sort(t[ever]), when, "left")
    return n1, n - n1, (since < t)[e == 1]


def cox_two(t, e, since, rounds=30):
    """部分概似，只有一個 0/1 變數。回傳 (log 風險比, 標準誤)。"""
    n1, n0, d1 = risk_counts(t, e, since)
    b = 0.0
    for _ in range(rounds):
        p = n1 * np.exp(b) / (n1 * np.exp(b) + n0)           # 在場的人裡，退的是組內那位的機率
        step = np.clip((d1 - p).sum() / (p * (1 - p)).sum(), -1, 1)   # 一次最多走 1，免得衝過頭
        b += step
        if abs(step) < 1e-10:
            break
    return b, 1 / np.sqrt((p * (1 - p)).sum())


def show(b, se):
    return f"{np.exp(b):.2f}（{np.exp(b - 1.96 * se):.2f}～{np.exp(b + 1.96 * se):.2f}）"
