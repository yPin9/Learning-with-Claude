"""用你事先訂好的計分重排 14 位：uv run python practice-c/rank.py 1 1 1 1（Q1～Q4 的比重，0＝不算）"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import rows                              # noqa: E402

GUT, RUNS = "整體印象", 4000


@lru_cache
def scores():
    iv = [r for r in rows("interviews") if r["question"] != GUT]
    ids, who, qs = (sorted({r[k] for r in iv}) for k in ("cand_id", "interviewer", "question"))
    cell = {(r["cand_id"], r["interviewer"], r["question"]): r["score"] for r in iv}
    if len(cell) != len(ids) * len(who) * len(qs): raise ValueError("有人漏打分數，先補齊再比較")
    return ids, np.array([[[cell[c, i, q] for q in qs] for i in who] for c in ids], float)


@lru_cache
def table(w):
    """{代號: (平均, 名次下緣, 名次上緣, 進前四的百分比)}，依平均由高到低。重抽四位面試官與有計分的題目。"""
    ids, S = scores()
    w = np.array(w, float)
    if len(w) != 4 or (w < 0).any() or w.sum() == 0: raise ValueError("要四個不是負的比重，至少一個大於 0")
    mean = lambda X, v: (X * v).sum(2).mean(1) / v.sum()
    base, use, r = mean(S, w), np.flatnonzero(w), np.random.default_rng(4)
    ranks = np.empty((RUNS, len(ids)), int)
    for t in range(RUNS):
        X = S[:, r.integers(0, 4, 4)]
        q = use[r.integers(0, len(use), len(use))]
        s = mean(X[:, :, q], w[q]) + r.normal(0, 1e-6, len(ids))
        ranks[t, np.argsort(-s)] = np.arange(1, len(ids) + 1)
    lo, hi = np.percentile(ranks, [5, 95], axis=0)
    return {ids[i]: (float(base[i]), int(round(lo[i])), int(round(hi[i])), int(round(100 * (ranks[:, i] <= 4).mean()))) for i in np.argsort(-base, kind="stable")}


if __name__ == "__main__":
    try: w = tuple(float(x) for x in sys.argv[1:]); t = table(w)
    except ValueError as e: print(f"用法：rank.py 1 1 1 1（{e}）"); sys.exit(2)
    print("[計分] " + "、".join(f"Q{i + 1} {x:g}" for i, x in enumerate(w)) + f"；重抽 {RUNS} 次")
    for c, (m, a, b, p) in t.items(): print(f"  {c}  平均 {m:.2f}  第 {a}～{b} 名｜進前四 {p}%")
