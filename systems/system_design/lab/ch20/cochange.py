"""從 2026 年 360 次改動，看哪些模組一起改；再窮舉所有切法，算有多少改動會跨過邊界。"""
import sys
from collections import Counter, defaultdict
from itertools import combinations

sys.path.insert(0, ".")
from sdlab import costs
from sdlab.stats import table

ROWS = costs.read("changes.csv")
CHANGES, WHO, WHEN = defaultdict(set), defaultdict(set), {}
for r in ROWS: CHANGES[r["change_id"]].add(r["module"]); WHO[r["module"]].add(r["author"]); WHEN[r["change_id"]] = r["day"]
SETS = list(CHANGES.values()); N = len(SETS)
MODS = sorted({m for s in SETS for m in s})
SOLO = Counter(m for s in SETS for m in s)


def crossing(groups):
    """跨過邊界的改動次數：一次改動碰到兩組以上。"""
    where = {m: i for i, g in enumerate(groups) for m in g}
    return sum(len({where[m] for m in s}) > 1 for s in SETS)


def partitions(items, k):
    """把 items 分成剛好 k 組的所有分法，不重複。"""
    if k == 1: yield [list(items)]; return
    if len(items) == k: yield [[x] for x in items]; return
    if len(items) < k: return
    head, *rest = items
    for p in partitions(rest, k - 1): yield [[head], *p]
    for p in partitions(rest, k):
        for i in range(k): yield [*p[:i], [head, *p[i]], *p[i + 1:]]


def split(*alone):
    """把 alone 裡的每一組切出去，其他留在一起。"""
    out = {m for g in alone for m in g}; return [*alone, [m for m in MODS if m not in out]]


def main():
    print(f"[2026 年 {N} 次改動] 只碰一個模組 {sum(len(s) == 1 for s in SETS)} 次；最少的模組也有 {min(len(w) for w in WHO.values())} 個人改過")
    rows = []
    for a, b in combinations(MODS, 2):
        k = sum({a, b} <= s for s in SETS)
        if k: rows.append((k / N / (SOLO[a] / N * SOLO[b] / N), a, b, k))
    rows.sort(reverse=True)
    table([(f"{a}＋{b}", k, f"{k / SOLO[a]:.0%}", f"{k / SOLO[b]:.0%}", f"{lift:.1f}") for lift, a, b, k in rows if k >= 9],
          ["一對模組", "一起改", "前者改動中占", "後者改動中占", "提升度"], right=(1, 2, 3, 4))
    print("[窮舉所有切法] 跨邊界的改動")
    for k in (2, 3, 4):
        P = sorted(((crossing(p), p) for p in partitions(MODS, k)), key=lambda x: x[0])
        show = lambda p: " │ ".join("＋".join(g) for g in sorted(p, key=len))
        print(f"  {k} 份：{len(P):,} 種。最少 {P[0][0]} 次（{P[0][0] / N:.0%}）{show(P[0][1])}")
        print(f"  {'':>14}最多 {P[-1][0]} 次（{P[-1][0] / N:.0%}）{show(P[-1][1])}")
    print("[會議上提出的切法] 假設每次跨服務的改動多花 0.5 人日（兩次部署、相容期、聯調）")
    named = [("只切出 auth（D08，已經做了）", split(["auth"])), ("切出 notify", split(["notify"])), ("切出 importer", split(["importer"])),
             ("importer＋notify 一起切出", split(["importer", "notify"])), ("billing＋reports 一起切出", split(["billing", "reports"])),
             ("每個模組一個服務", [[m] for m in MODS])]
    table([(n, crossing(g), f"{crossing(g) / N:.0%}", f"{crossing(g) / 2:.0f}") for n, g in named], ["切法", "跨邊界", "占全部", "一年多花人日"], right=(1, 2, 3))
    both = Counter(WHEN[c] >= "2026-07-01" for c, s in CHANGES.items() if {"importer", "notify"} <= s)
    print(f"[基準] importer 與 notify 同時改：上半年 {both[False]} 次，下半年 {both[True]} 次")


if __name__ == "__main__": main()
