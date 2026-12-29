"""Ch 34 共用：邀請信的資料、「差除以差」、弱工具也不會壞的區間。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def load(**kw):
    """回傳 (收到信, 有卡, 單數, 整張表, 封著的答案)，前三個是 numpy 陣列。"""
    df, truth = world.card_invite(**kw)
    return *(df[c].to_numpy(float) for c in ("invited", "card", "orders")), df, truth


def gap(v, z):
    return v[z == 1].mean() - v[z == 0].mean()


def movers(v, d, z, card=1):
    """順從者在「有卡」（card=1）或「沒卡」（card=0）時，v 的平均。只用寄信組和沒寄組的差。"""
    k = d if card else 1 - d
    return est.iv(v * k, k, z)[0]


def moments(y, d, z):
    """兩個差（單數、辦卡率）和它們的變異與共變異。"""
    V = sum(np.cov(y[z == a], d[z == a]) / (z == a).sum() for a in (0, 1))
    return gap(y, z), gap(d, z), V[0, 0], V[1, 1], V[0, 1]


def safe(a, b, vaa, vbb, vab, c=1.96 ** 2):
    """一個一個候選值 β 去檢定「a − β·b ＝ 0」，留下沒被否決的（Anderson–Rubin）。
    條件是 A·β² − 2B·β ＋ C ≤ 0。回傳 (下, 上, 是不是有限的一段)；不是有限的就填 ±無限大。"""
    A, B, C = b * b - c * vbb, a * b - c * vab, a * a - c * vaa
    root = np.sqrt(np.maximum(B * B - A * C, 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        lo, hi = (B - root) / A, (B + root) / A
    return np.where(A > 0, lo, -np.inf), np.where(A > 0, hi, np.inf), A > 0


def rejects(beta, a, b, vaa, vbb, vab, c=1.96 ** 2):
    return (a - beta * b) ** 2 > c * (vaa - 2 * beta * vab + beta * beta * vbb)
