"""規格曲線：同一個問題（對持卡人的效果）、48 種說得過去的做法，一次全部算出來。"""
import itertools
import sys

import numpy as np
from pipe import est, world
from stlab import txt

SHAPE = {"直線": lambda v: v[:, None], "加平方": lambda v: np.column_stack([v, v ** 2]), "取 log": lambda v: np.log1p(v)[:, None],
         "一格一格": lambda v: est.dummies(np.minimum(v, 12))}
HOW = ("迴歸", "加權", "補值")
SPECS = list(itertools.product(SHAPE, (False, True), (False, True), HOW))  # 4 × 2 × 2 × 3 ＝ 48


def one(y, d, X, how):
    """回傳（估計值, 對照組裡權重最大的一個人占幾成）。"""
    if how == "迴歸":
        return est.ols(y, np.column_stack([d, X])).b[0], 0
    if how == "加權":  # 傾向分數加權，目標是持卡人（ATT）
        e = 1 / (1 + np.exp(-X @ est.logit(d, X).b))
        w = (e / (1 - e))[d == 0]
        return est.ipw(y, d, e, "ATT").est, w.max() / w.sum()
    b = np.linalg.lstsq(X[d == 0], y[d == 0], rcond=None)[0]  # 用未持卡的人學「沒有卡會點幾單」，替持卡人補上
    return (y[d == 1] - X[d == 1] @ b).mean(), 0


def curve(df):
    y, d, n, out = df.orders.to_numpy(float), df.card.to_numpy(float), len(df), []
    zones, who = est.dummies(df.region), df[["tenure", "dist", "office"]].to_numpy(float)
    for shape, more, zone, how in SPECS:
        X = np.column_stack([np.ones(n), SHAPE[shape](df.orders_pre.to_numpy(float))] + [who] * more + [zones] * zone)
        out.append(one(y, d, X, how))
    return np.array(out).T


def draw(v, line=1.27, rows=11):
    o = np.argsort(v)
    lo, hi = min(v.min(), line), max(v.max(), line)
    at = lambda x: int(round((x - lo) / (hi - lo) * (rows - 1)))
    grid = [[" "] * len(v) for _ in range(rows)]
    grid[at(line)] = ["┄"] * len(v)
    for c, i in enumerate(o):
        grid[at(v[i])][c] = "●"
    for r in reversed(range(rows)):
        print(f"  {lo + (hi - lo) * r / (rows - 1):>12.2f} │{''.join(grid[r])}".rstrip() + ("  ← 打平點" if r == at(line) else ""))
    print(f"  {'':>12} └{'─' * len(v)}")
    for k, name in [(0, s) for s in SHAPE] + [(1, "＋背景三欄"), (2, "＋營運區")] + [(3, h) for h in HOW]:
        print("  " + txt.pad(name, 12, right=True) + " │" + "".join("▪" if SPECS[i][k] in (name, True) else " " for i in o).rstrip())


if __name__ == "__main__":
    for conf in ("hidden", "observed"):
        df, truth = world.card_observational(confounding=conf)
        v, top = curve(df)
        ok = top < 0.01  # 診斷：沒有任何一位對照的人占超過 1% 的權重（只看權重，不看估計值）
        print(f"[{conf}] {len(v)} 種做法：最小 {v.min():.2f}、中位數 {np.median(v):.2f}、最大 {v.max():.2f}")
        if conf == "hidden":
            draw(v)
        print(f"  診斷沒過的 {np.sum(~ok)} 種，都是「直線＋加權」嗎：{all(SPECS[i][0] == '直線' and SPECS[i][3] == '加權' for i in np.flatnonzero(~ok))}；"
              f"權重最大的一個人占 {100 * top[~ok].min():.1f}%～{100 * top[~ok].max():.1f}%，估計 {v[~ok].min():.2f}～{v[~ok].max():.2f}")
        v = v[ok]
        print(f"  剩下 {len(v)} 種：{v.min():.2f}～{v.max():.2f}，大於打平點的 {np.sum(v > 1.27)} 種")
        print(f"  打開答案：對持卡人真正的效果 {truth['ATT']:.2f}；{len(v)} 種裡小於或等於它的 {np.sum(v <= truth['ATT'])} 種")
