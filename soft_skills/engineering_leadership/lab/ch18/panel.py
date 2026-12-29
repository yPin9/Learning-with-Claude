"""把 interviews.csv 排成矩陣。S[候選人, 面試官, 題目]；G[候選人, 面試官]＝整體印象。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows

NAMES = {"P03": "你", "P05": "宗翰", "P06": "佳穎", "P20": "P20"}
GUT = "整體印象"


def load():
    iv = rows("interviews")
    cands, raters = sorted({r["cand_id"] for r in iv}), sorted({r["interviewer"] for r in iv})
    qs = sorted({r["question"] for r in iv} - {GUT})
    cell = {(r["cand_id"], r["interviewer"], r["question"]): r["score"] for r in iv}
    if len(cell) != len(cands) * len(raters) * (len(qs) + 1):
        raise ValueError("有人漏打分數，先補齊再比較")
    S = np.array([[[cell[c, i, q] for q in qs] for i in raters] for c in cands], float)
    G = np.array([[cell[c, i, GUT] for i in raters] for c in cands], float)
    return cands, raters, qs, S, G


def top(score, k=4):
    """分數最高的 k 位；同分時照編號，實務上請當成平手。"""
    return [int(i) for i in np.argsort(-np.asarray(score), kind="stable")[:k]]


def corr(a, b):
    return float(np.corrcoef(a, b)[0, 1])


def corr_ci(a, b, n=4000, seed=7):
    """重抽候選人的 95% 區間。只有 14 人，所以會很寬。"""
    r, a, b = np.random.default_rng(seed), np.asarray(a), np.asarray(b)
    v = []
    while len(v) < n:
        i = r.integers(0, len(a), len(a))
        if a[i].std() and b[i].std():
            v.append(corr(a[i], b[i]))
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))
