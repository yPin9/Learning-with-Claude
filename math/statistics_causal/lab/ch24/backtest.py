"""兩種驗證：隨機抽幾週當考題，還是只准用過去考未來。"""
import numpy as np

from common import columns, txt, weekly


def near_two(t, y, ask):
    """拿手上離這一週最近的兩週平均。"""
    return np.array([y[np.argsort(np.abs(t - a), kind="stable")[:2]].mean() for a in ask])


def last_week(t, y, ask):
    return np.full(len(ask), y[-1])


def last_year(t, y, ask):
    """去年同一週，加上這一年的成長（最近 8 週比去年同期的 8 週多多少）。"""
    return np.array([y[a - 52] for a in ask]) + y[-8:].mean() - y[-60:-52].mean()


def curve(t, y, ask):
    return columns(ask) @ np.linalg.lstsq(columns(t), y, rcond=None)[0]


N, AHEAD = 130, 4
rolls = dict(離得最近的兩週=near_two, 上一週=last_week, 去年同週加成長=last_year, 趨勢加季節=curve)
shuffled = dict(離得最近的兩週=near_two, 趨勢加季節=curve)
err = {}
for s in range(150):
    y, t = weekly(N, 9_000 + s), np.arange(N)
    fold = np.random.default_rng(s).permutation(N) % 5
    for name, f in shuffled.items():
        e = np.concatenate([f(t[fold != k], y[fold != k], t[fold == k]) - y[fold == k] for k in range(5)])
        err.setdefault((name, "隨機"), []).append(np.sqrt(np.mean(e ** 2)))
    for name, f in rolls.items():
        e = [f(t[:o], y[:o], [o + AHEAD - 1])[0] - y[o + AHEAD - 1] for o in range(80, N - AHEAD + 1)]
        err.setdefault((name, "滾動"), []).append(np.sqrt(np.mean(np.square(e))))
print(f"[預測 {AHEAD} 週後的典型誤差，千單] 150 條 {N} 週的資料")
print(txt.table([[n, f"{np.mean(err[n, '隨機']):.1f}" if n in shuffled else "—", f"{np.mean(err[n, '滾動']):.1f}"] for n in rolls], ["方法", "隨機抽考題", "只用過去考未來"]))
first = np.array(err["離得最近的兩週", "隨機"]) < np.array(err["趨勢加季節", "隨機"])
second = np.array(err["離得最近的兩週", "滾動"]) < np.array(err["趨勢加季節", "滾動"])
print(f"  「離得最近的兩週」贏過「趨勢加季節」：隨機抽 {100 * first.mean():.0f}%，只用過去 {100 * second.mean():.0f}%")
