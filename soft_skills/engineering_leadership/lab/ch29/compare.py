"""AI 占比高的變更和沒用的，粗比一次，再只在同一位作者、同一種大小裡比一次。

ai_share 是作者自己填的。這份合成資料裡，占比 0.3 以上的寫作時間被設定得比較短，而且變更被設定得比較大；
真實世界不會告訴你這件事。
"""
import sys
from collections import defaultdict
from datetime import datetime as D
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import AI_DAY, between, hours, rows

SIZE = [(0, 60, "小（60 行以下）"), (60, 200, "中（60～199 行）"), (200, 10 ** 6, "大（200 行以上）")]
STAGE = {"寫": ("first_commit", "opened"), "等審查": ("opened", "first_review")}


def size(p): return next(n for a, b, n in SIZE if a <= p["lines"] < b)
def took(p, k): return hours(p[STAGE[k][0]], p[STAGE[k][1]])


def groups():
    prs = between(rows("prs"), "opened", AI_DAY, D(2027, 1, 1))
    return [p for p in prs if p["ai_share"] >= .5], [p for p in prs if p["ai_share"] == 0]


def within(hi, lo, key, k):
    """每一格裡各自比 log 時間，再依格子大小加權。回傳高占比那群的倍數和用到的格子數。"""
    cell = defaultdict(lambda: ([], []))
    for i, g in enumerate((hi, lo)):
        for p in g: cell[key(p)][i].append(np.log(max(took(p, k), .1)))
    use = [(np.mean(a) - np.mean(b), len(a) * len(b) / (len(a) + len(b))) for a, b in cell.values() if a and b]
    if not use: raise ValueError("沒有任何一格兩邊都有資料")
    return np.exp(np.average([d for d, _ in use], weights=[w for _, w in use])), len(use)


if __name__ == "__main__":
    hi, lo = groups()
    print(f"[5/18～12/31，五隊] AI 占比一半以上 {len(hi)} 個、零占比 {len(lo)} 個")
    for name, g in (("高占比", hi), ("零占比", lo)):
        print(f"  {name}：行數中位 {np.median([p['lines'] for p in g]):.0f}、200 行以上占 {np.mean([p['lines'] >= 200 for p in g]):.0%}｜寫 {np.median([took(p, '寫') for p in g]):.0f} 小時、等審查 {np.median([took(p, '等審查') for p in g]):.0f} 小時")
    print("[高占比是零占比的幾倍] 1.00＝一樣")
    r = np.random.default_rng(29)
    for k in STAGE:
        for label, key in (("直接比", lambda p: 0), ("同一位作者", lambda p: p["author"]), ("同一位作者、同一種大小", lambda p: (p["author"], size(p)))):
            m, n = within(hi, lo, key, k)
            bs = [within([hi[i] for i in r.integers(0, len(hi), len(hi))], [lo[i] for i in r.integers(0, len(lo), len(lo))], key, k)[0] for _ in range(300)]
            print(f"  {k}｜{label}：{m:.2f}（{np.percentile(bs, 2.5):.2f}～{np.percentile(bs, 97.5):.2f}）")
    print("[占比是自己填的] 把真的用了一半以上的人，隨機讓三成填 0，再直接比一次寫的時間")
    lie = r.random(len(hi)) < .3
    m, _ = within([p for p, l in zip(hi, lie) if not l], lo + [p for p, l in zip(hi, lie) if l], lambda p: 0, "寫")
    print(f"  倍數 {within(hi, lo, lambda p: 0, '寫')[0]:.2f} → {m:.2f}")
    by = defaultdict(list)
    for p in between(rows("prs"), "opened", AI_DAY, D(2027, 1, 1)): by[p["author"]].append(p["ai_share"] > 0)
    v = sorted(np.mean(x) for x in by.values() if len(x) >= 20)
    print(f"[誰在用] {len(v)} 位送出 20 個以上的人，用過 AI 的變更占比 {v[0]:.0%}～{v[-1]:.0%}")
