"""分組稽核：遠端或請過長假的人，和其他人比，在三個關卡有沒有被不一樣地對待。"""
import sys
from datetime import datetime as D
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ch11")]
from adjusted import CAL, P, avg, away
from ellab.data import rows


def permutation(value, group, block=None, n=20000, seed=16):
    """差距＝這一群的平均 − 其他人的平均；隨機換標籤後，差距至少這麼大（雙尾）的比例。

    block 給定時只在同一格裡面換（例如同一隊），避免把隊與隊的差別算到這一群頭上。
    """
    v, g = np.asarray(value, float), np.asarray(group, bool)
    if len(v) != len(g) or g.all() or not g.any():
        raise ValueError("兩群都要有人，而且長度要一樣")
    b = np.zeros(len(v), int) if block is None else np.unique(block, return_inverse=True)[1]
    diff = lambda m: v[m].mean() - v[~m].mean()
    seen, r, hit, cells = diff(g), np.random.default_rng(seed), 0, [np.flatnonzero(b == k) for k in np.unique(b)]
    for _ in range(n):
        m = g.copy()
        for c in cells:
            m[c] = g[r.permutation(c)]
        hit += abs(diff(m)) >= abs(seen) - 1e-9
    return seen, hit / n


if __name__ == "__main__":
    ids = [c["person_id"] for c in CAL]
    g, team = [away(i) for i in ids], [c["team"] for c in CAL]
    work = {i: [p["type"] == "功能" for p in rows("prs") if p["author"] == i and D(2026, 1, 1) <= p["opened"] < D(2026, 7, 1)] for i in ids}
    table = [("派工：做功能的變更占比", [np.mean(work[i]) for i in ids]),
             ("打分：同事給的平均", [avg(i, "peer") for i in ids]),
             ("打分：主管給的平均", [avg(i, "manager") for i in ids]),
             ("提案：主管提的等第", [c["proposed"] for c in CAL]),
             ("校準：會上改了多少", [c["final"] - c["proposed"] for c in CAL])]
    print(f"[2026 上半年] 遠端或請過長假 {sum(g)} 人，其他 {len(g) - sum(g)} 人")
    print("  關卡                    這一群   其他人   差距    全部重排   只在同隊內重排")
    for name, v in table:
        v = np.array(v, float)
        d, p = permutation(v, g)
        _, q = permutation(v, g, team)
        print(f"  {name:<12}  {v[g].mean():6.2f}   {v[~np.array(g)].mean():6.2f}   {d:+.2f}   {p:7.2%}   {q:7.2%}")
    print("[把兩種人分開] 會上被下調：")
    for name, f in (("遠端", lambda p: p["work_mode"] == "remote"), ("請過長假", lambda p: p["leave_days_2026h1"] > 0)):
        x = [c for c in CAL if f(P[c["person_id"]])]
        can = [c for c in x if c["proposed"] >= 3]
        print(f"  {name} {len(x)} 人，其中提案 3 分以上 {len(can)} 人，被下調 {sum(c['final'] < c['proposed'] for c in x)} 人")
