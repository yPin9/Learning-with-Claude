"""本章共用：一頁結帳的資料、對照組消費當母體、直立的區間圖。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def checkout():
    """回傳 (每人一列的資料, 封著的答案)。"""
    return world.checkout_ab()


def spend():
    df, _ = checkout()
    return df.spend[df.arm == 0].to_numpy(float)


def upright(lo, hi, truth, rows=13):
    """每一直行是一個區間；沒套中的畫成 ╳；橫線是真值。"""
    a, b = lo.min(), hi.max()
    at = lambda v: int(round((b - v) / (b - a) * (rows - 1)))  # noqa: E731
    grid = [[" "] * len(lo) for _ in range(rows)]
    for c in range(len(lo)):
        grid[at(truth)][c] = "─"
    for c, (l, h) in enumerate(zip(lo, hi)):
        mark = "│" if l <= truth <= h else "╳"
        for r in range(at(h), at(l) + 1):
            grid[r][c] = "┼" if r == at(truth) and mark == "│" else mark
    side = [f"{b:>5.0f}" if r == 0 else f"{a:>5.0f}" if r == rows - 1 else f"{truth:>5.0f}" if r == at(truth) else " " * 5 for r in range(rows)]
    return "\n".join(f"{s} {''.join(g)}".rstrip() for s, g in zip(side, grid))


def wald(k, n, z=1.959964):
    p = k / n
    h = z * np.sqrt(p * (1 - p) / n)
    return p - h, p + h
