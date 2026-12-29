"""本章共用：降價之前的每週單量、趨勢與季節的欄位、自相關、會記得上一期的雜訊。"""
import functools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

PHI, SHOCK, SLOPE = 0.55, 3.2, 0.35  # 工廠的設定（world.fee_change）：雜訊的記憶、每週新的衝擊、每週成長


def weekly(n=80, seed=6):
    """n 週的全台單量（千單），沒有降價。seed=6 的前 80 週和 fee_change() 降價前完全相同。"""
    return world.fee_change(n + 1, change=n, seed=seed)[0].y.to_numpy()[:n]


def columns(weeks, trend=True, waves=2):
    """常數、趨勢、兩組以 52 週為一輪的正弦與餘弦。"""
    t = np.asarray(weeks, float)
    out = [np.ones(len(t))] + ([t] if trend else [])
    for k in range(1, waves + 1):
        out += [np.sin(2 * np.pi * k * t / 52), np.cos(2 * np.pi * k * t / 52)]
    return np.column_stack(out)


def acf(v, lags):
    """自相關：這個數列和「自己往後挪 k 期」的相關。"""
    v = np.asarray(v, float) - np.mean(v)
    return np.array([v[k:] @ v[:len(v) - k] / (v @ v) for k in range(lags + 1)])


def ar1(g, phi, sd, reps, n):
    """reps 條長度 n 的雜訊：這期 ＝ phi × 上期 ＋ 新的衝擊（標準差 sd）。"""
    x = g.normal(0, sd, (reps, n))
    x[:, 0] /= np.sqrt(1 - phi ** 2)
    for k in range(1, n):
        x[:, k] += phi * x[:, k - 1]
    return x


def near(phi, n):
    """n×n 的方格：相隔 k 期的兩格，相關是 phi 的 k 次方。"""
    return float(phi) ** np.abs(np.subtract.outer(np.arange(n), np.arange(n)))


@functools.lru_cache(None)
def _shown(raw, shape):
    """真正的記憶是 grid 上每個值時，殘差隔一期的自相關平均會顯示多少。同一組欄位只算一次。"""
    X, grid = np.frombuffer(raw).reshape(shape), np.linspace(0, 0.95, 39)
    M = np.eye(shape[0]) - X @ np.linalg.inv(X.T @ X) @ X.T
    left = [M @ near(p, shape[0]) @ M for p in grid]
    return [np.trace(C, 1) / np.trace(C[:-1, :-1]) for C in left], grid


def ar_fit(y, X):
    """最小平方法＋AR(1) 雜訊。回傳 (係數, 係數的標準誤, 記憶 phi, 雜訊的標準差, 殘差)。
    殘差是配完欄位剩下的，看起來比真正的雜訊健忘；所以先問「真正的記憶是 p 時，殘差平均會顯示多少」，再倒推。"""
    n, H = len(y), np.linalg.inv(X.T @ X)
    b = H @ X.T @ y
    M, e = np.eye(n) - X @ H @ X.T, y - X @ b
    phi = float(np.interp((e[1:] @ e[:-1]) / (e[:-1] @ e[:-1]), *_shown(X.tobytes(), X.shape)))
    R = near(phi, n)
    var = e @ e / np.trace(M @ R @ M)
    return b, np.sqrt(var * np.diag(H @ X.T @ R @ X @ H)), phi, np.sqrt(var), e


def forecast(y, h):
    """往後 h 期。回傳 (預測, 誤差的共變異矩陣 h×h, phi)。
    預測 ＝ 趨勢與季節往後畫 ＋ 最後一期的殘差逐期淡出；誤差 ＝ 還沒發生的衝擊 ＋ 線本身畫歪。"""
    n = len(y)
    X, F = columns(range(n)), columns(range(n, n + h))
    b, _, phi, sd, e = ar_fit(y, X)
    fade = phi ** np.arange(1, h + 1)
    use = F @ np.linalg.inv(X.T @ X) @ X.T                   # 過去每一期的雜訊，各推動預測多少
    use += np.outer(fade, (np.eye(n) - X @ np.linalg.inv(X.T @ X) @ X.T)[-1])
    miss = np.hstack([-use, np.eye(h)])                      # 誤差 ＝ 未來的雜訊 − 過去雜訊造成的偏移
    return F @ b + fade * e[-1], sd ** 2 * miss @ near(phi, n + h) @ miss.T, phi
