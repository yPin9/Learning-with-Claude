"""本章共用：把同一份實驗切成二十種看法，以及「重發標籤」造出完全沒有效果的世界（Ch 8）。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

Z = stats.norm.ppf(0.975)


def two_sided(z):
    return 2 * stats.norm.sf(np.abs(z))


def groups(df):
    """十種人，全部只用分派前就知道的屬性。"""
    return {"全部": np.ones(len(df), bool), "新用戶": df.new_user == 1, "老用戶": df.new_user == 0, "舊手機": df.old_phone == 1, "新手機": df.old_phone == 0,
            "第一週到": df.day < 7, "第二週到": df.day >= 7, "前期 0 單": df.orders_pre == 0, "前期 1–2 單": df.orders_pre.between(1, 2), "前期 3 單以上": df.orders_pre >= 3}


def views(df, metrics=(("單數", "orders"), ("金額", "spend"))):
    """二十種看法：[(名稱, 每人的數字, 哪些人)]。"""
    return [(f"{g}的每人{m}", df[c].to_numpy(float), np.asarray(k)) for g, k in groups(df).items() for m, c in metrics]


def relabel(cols, reps, g, chunk=500):
    """把新舊版的標籤重發 reps 次。cols 是 [(數字, 哪些人)]；回傳 (reps, 欄數) 的 z 與差距。"""
    Y = np.stack([np.where(k, y, 0) for y, k in cols], 1).astype(np.float32)
    K = np.stack([k for _, k in cols], 1).astype(np.float32)
    S, Q, N = Y.sum(0), (Y ** 2).sum(0), K.sum(0)
    zs, ds = [], []
    for r in sim.chunks(reps, 1, chunk):
        A = g.integers(0, 2, (r, len(Y))).astype(np.float32)
        n1, s1, q1 = A @ K, A @ Y, A @ (Y ** 2)
        n0, s0, q0 = N - n1, S - s1, Q - q1
        d = s1 / n1 - s0 / n0
        se = np.sqrt((q1 / n1 - (s1 / n1) ** 2) / n1 + (q0 / n0 - (s0 / n0) ** 2) / n0)
        zs.append(d / se)
        ds.append(d)
    return np.concatenate(zs), np.concatenate(ds)
