"""不先告訴模型誰是哪一群，讓它把受訪者分成兩種人，再回頭看四個區隔各有幾成。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch11")]
import numpy as np
from pslib import data, pricing
from pslib.fmt import table
from recover import fit


def split(C, k=2, seed=0):
    """EM：先亂分，再輪流「估每一種人的喜好」與「重算每個人比較像哪一種」。回傳 (占比, 係數, 每個人的機率, 對數概似)。"""
    if k < 2: raise ValueError("至少要兩種人")
    X, y = pricing.cbc_design(C); ids, who = np.unique(C.rid.to_numpy(), return_inverse=True); q = np.random.default_rng(seed).dirichlet([1.0] * k, len(ids)); old = -np.inf
    for _ in range(500):
        B = [fit(X, y, q[who, j])[0] for j in range(k)]; pi = q.mean(0); n = np.arange(len(y))
        ll = np.column_stack([np.log(pi[j]) + np.bincount(who, np.log(pricing.mnl_prob(X, B[j])[n, y])) for j in range(k)]); top = ll.max(1, keepdims=True); tot = (top[:, 0] + np.log(np.exp(ll - top).sum(1))).sum(); q = np.exp(ll - top); q /= q.sum(1, keepdims=True)
        if tot - old < 1e-6: break
        old = tot
    o = np.argsort([b[0] for b in B]); return pi[o], [B[i] for i in o], q[:, o], tot


if __name__ == "__main__":
    C = pricing.conjoint(); pi, B, q, ll = max((split(C, seed=s) for s in range(4)), key=lambda t: t[3]); seg = C.groupby("rid").segment.first()
    w = [pricing.wtp(b) for b in B]; print("[分成兩種人] 模型不知道誰是診所、誰是單店"); table([["占受訪者", *[f"{p:.0%}" for p in pi]], *[[c, *[f"{x[c]:,.0f}" for x in w]] for c in w[0]]], ["每店每月，元", "第一種", "第二種"])
    print("[四群裡，第二種人各有幾成]"); table([[s, len(g), f"{(g[:, 1] > .5).sum()} 人", f"{(g.max(1) < .8).sum()} 人"] for s in data.SEGMENTS for g in [q[(seg == s).to_numpy()]]], ["", "受訪者", "比較像第二種", "分不清楚的"])
    try: split(C, k=1)
    except ValueError as e: print(f"[邊界] {e}")
