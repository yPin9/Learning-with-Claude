"""十二位候選人、三位面試官、五個面向（合成資料）。看鬆緊、一致性、五格是不是真的在量五件事。
沒有錄取之後的表現，所以這裡只能說「分數穩不穩」，不能說「分數準不準」。"""
import csv
import itertools
import random
import sys

sys.path.insert(0, ".")
from sdlab.case import SEED
from sdlab.stats import mean, table

WHO, DIM = ("文彬", "阿倫", "若薇"), ("釐清需求", "量級", "設計與取捨", "失敗處理", "溝通")


def load(path="data/interview_scores.csv"):
    S = {(r["candidate"][-2:], r["interviewer"], r["dimension"]): int(r["score"]) for r in csv.DictReader(open(path, encoding="utf-8"))}
    C = sorted({c for c, _, _ in S}); gone = [k for k in itertools.product(C, WHO, DIM) if k not in S]
    if not C or gone: raise ValueError(f"缺 {len(gone)} 格分數，不能當成 0 分或跳過")
    return S, C


def corr(x, y):
    a, b = mean(x), mean(y); top = sum((i - a) * (j - b) for i, j in zip(x, y))
    down = (sum((i - a) ** 2 for i in x) * sum((j - b) ** 2 for j in y)) ** .5
    if not down: raise ValueError("有一邊每個人都同分，算不出相關")
    return top / down


def person(S, c, whos=WHO): return mean([S[c, w, d] for w in whos for d in DIM])


def one_each(S, C, adjust, rng):
    """每位候選人隨機分到一位面試官（每人面四位）；adjust：先減掉那位面試官這一批的平均。回傳前四名。"""
    who = [w for w in WHO for _ in range(len(C) // len(WHO))] + list(WHO[:len(C) % len(WHO)]); rng.shuffle(who); got = {c: person(S, c, (w,)) for c, w in zip(C, who)}
    if adjust:
        base = {w: mean([got[c] for c, v in zip(C, who) if v == w]) for w in WHO}; got = {c: got[c] - base[w] for c, w in zip(C, who)}
    return set(sorted(C, key=lambda c: (-got[c], rng.random()))[:4])


if __name__ == "__main__":
    S, C = load()
    print("[鬆緊] 每格是十二位候選人的平均；滿分 4"); table([(w, *(f"{mean([S[c, w, d] for c in C]):.1f}" for d in DIM), f"{mean([person(S, c, (w,)) for c in C]):.2f}", sum(person(S, c, (w,)) >= 3 for c in C)) for w in WHO],
                                                      ["", *DIM, "全部", "平均 3 分以上的人數"], right=range(1, 8))
    print("[兩兩一致]"); rng, rows = random.Random(SEED), []
    for a, b in itertools.combinations(WHO, 2):
        P = [(S[c, a, d], S[c, b, d]) for c in C for d in DIM]; near = mean([abs(x - y) <= 1 for x, y in P]); luck = []
        for _ in range(500):
            m = dict(zip(C, rng.sample(C, len(C)))); luck.append(mean([abs(S[c, a, d] - S[m[c], b, d]) <= 1 for c in C for d in DIM]))
        rows.append((f"{a}、{b}", f"{mean([x == y for x, y in P]):.0%}", f"{near:.0%}", f"{mean(luck):.0%}", f"{corr([person(S, c, (a,)) for c in C], [person(S, c, (b,)) for c in C]):.2f}"))
    table(rows, ["", "完全同分", "差一分以內", "把人洗牌之後，差一分以內", "候選人平均的相關"], right=(1, 2, 3, 4))
    same = [corr([S[c, a, d] for c in C], [S[c, b, d] for c in C]) for d in DIM for a, b in itertools.combinations(WHO, 2)]
    other = [corr([S[c, w, d] for c in C], [S[c, w, e] for c in C]) for w in WHO for d, e in itertools.combinations(DIM, 2)]
    print(f"[五格量到幾件事] 同一面向、不同面試官的相關 {mean(same):.2f}；不同面向、同一位面試官的相關 {mean(other):.2f}")
    cell = [S[c, WHO[-1], DIM[-1]] for c in C]; print(f"  {WHO[-1]}的「{DIM[-1]}」只出現過：{'、'.join(f'{v} 分 {cell.count(v)} 人' for v in sorted(set(cell)))}")
    gap = [(c, d) for c in C for d in DIM if max(S[c, w, d] for w in WHO) - min(S[c, w, d] for w in WHO) >= 2]; print(f"[要討論的格] 60 格裡，三個人差兩分以上的有 {len(gap)} 格")
    full = sorted(C, key=lambda c: (-round(person(S, c), 6), c)); print("[名次] 三個人都面，平均：" + "、".join(f"{c}（{person(S, c):.2f}）" for c in full[:7]))
    off = {w: mean([person(S, c, (w,)) for c in C]) for w in WHO}; fixed = sorted(C, key=lambda c: (-round(mean([person(S, c, (w,)) - off[w] for w in WHO]), 6), c)); print(f"  扣掉鬆緊之後，名次{'完全一樣' if fixed == full else '有變'}")
    top = set(full[:4]); hit = lambda adj: mean([len(one_each(S, C, adj, rng) & top) for _ in range(4_000)])
    print(f"  如果每人只給一位面試官面：前四名平均對到 {hit(False):.1f} 位；先扣掉鬆緊再比 {hit(True):.1f} 位；三個人都面是 4 位（以它為準）")
