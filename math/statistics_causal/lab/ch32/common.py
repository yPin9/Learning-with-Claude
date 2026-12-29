"""Ch 32 共用：四批 × 60 週的平均表，和三種估計式。每一種都只是「替 240 格各給一個權重」。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

NAMES = ["第一批", "第二批", "第三批", "沒上線"]
KEYS, START, N, T = ["early", "mid", "late", "never"], np.array([16, 28, 40, 0]), np.array([12, 12, 8, 8]), 60
WEEK = np.arange(1, T + 1)
ON = (START[:, None] > 0) & (WEEK >= START[:, None])           # 4 × 60：這一批這一週有沒有上線
SHARE = ON * N[:, None] / (ON * N[:, None]).sum()              # 估計目標 ATT：每個「上線中的區週」一票


def panel(**kw):
    """回傳 (40 區 × 60 週, 每區是第幾批, 真正的效果, 原始長表, truth)。"""
    df, truth = world.rollout(**kw)
    wide = lambda v: v.to_numpy().reshape(world.REGIONS, -1)
    who = np.array([KEYS.index(c) for c in wide(df.cohort)[:, 0]])
    return wide(df.y), who, wide(truth.hidden.effect), df, truth


def by_cohort(Y, who):
    """(…, 40 區, 60 週) → (…, 4 批, 60 週) 的平均。"""
    return np.stack([Y[..., who == c, :].mean(-2) for c in range(4)], axis=-2)


def att(M, g, compare="notyet"):
    """第 g 批每一週的效果：和自己上線前一週比，再減掉對照組同期的變化。M 是 (…, 4, 60)。"""
    base, out = START[g] - 2, []                               # 上線前一週是第幾欄
    for j in range(T):
        ok = (START == 0) if compare == "never" else (START == 0) | (START > max(WEEK[j], START[g] - 1))
        ok = ok & (np.arange(4) != g)
        w = N * ok / (N * ok).sum() if ok.any() else np.full(4, np.nan)
        out.append((M[..., g, j] - M[..., g, base]) - ((M[..., j] - M[..., base]) @ w))
    return np.stack(out, axis=-1)


def cs(M, compare="notyet", share=SHARE):
    """Callaway–Sant'Anna：先算每一批每一週，再照 share 加權。"""
    return sum((att(M, g, compare) * share[g])[..., ON[g]].sum(-1) for g in range(3))


def twfe(M, on=ON):
    """每區一欄、每週一欄、有沒有上線一欄。M 是批的平均，所以用區數加權。"""
    w = N / N.sum()
    flat = lambda A: A - A.mean(-1, keepdims=True) - (w @ A)[..., None, :] + (w @ A).mean(-1)[..., None, None]
    d = flat(on * 1.0)
    return (N[:, None] * d * M).sum((-1, -2)) / (N[:, None] * d * d).sum()


def design(cells):
    """每批一欄、每週一欄，只留 cells 那些格子；回傳（加權後的 X, 權重）。"""
    c, t = np.nonzero(cells)
    X = np.zeros((len(c), 4 + T))
    X[np.arange(len(c)), c], X[np.arange(len(c)), 4 + t] = 1, 1
    return X, np.sqrt(N[c])


def impute(M, share=SHARE):
    """補值法：只用還沒上線的格子估出每批、每週的高低，補出「沒上線會是多少」，再相減。"""
    X, w = design(~ON)
    coef = np.linalg.pinv(X * w[:, None]) @ (M[..., ~ON] * w)[..., None]
    a, b = coef[..., :4, 0], coef[..., 4:, 0]
    return ((M - a[..., :, None] - b[..., None, :]) * share).sum((-1, -2))


def weights(f):
    """把 1 輪流放進每一格、其餘放 0，看答案動多少，就是那一格的權重。"""
    return f(np.eye(4 * T).reshape(-1, 4, T)).reshape(4, T)


def estimate(Y, who, W):
    """每一區先用權重壓成一個數字，再算平均與標準誤（各批分開，以區為單位）。"""
    z = (Y * W[who]).sum(-1)
    parts = [z[..., who == c] for c in range(4)]
    var = sum(p.var(-1, ddof=1) / p.shape[-1] for p in parts)
    return sum(p.mean(-1) for p in parts), np.sqrt(var)
