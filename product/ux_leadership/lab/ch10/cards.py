"""開放式卡片分類的分析：相似度矩陣 → 階層分群 → 找出放不穩的卡片 → 和舊導覽對照。"""
import csv
from collections import Counter, defaultdict
from itertools import combinations
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

people = defaultdict(dict)
for r in csv.DictReader(open("ch10/card_sort.csv", encoding="utf-8")):
    people[r["participant"]][r["card"]] = r["group"]
P = list(people.values())
cards = list(P[0])
N = len(cards)
S = np.array([[np.mean([p[a] == p[b] for p in P]) for b in cards] for a in cards])  # 兩張卡片被放在同一組的人數比例
at = lambda a, b: S[cards.index(a), cards.index(b)]
print(f"{len(P)} 人、{N} 張卡片")
print("[相似度舉例]")
for a, b in [("看本月帳單", "下載發票"), ("看我訂了哪些", "取消預約"), ("訂一間會議室", "取消預約"), ("找空的會議室", "新增會議室")]:
    print(f"  {at(a, b):4.0%}  {a}＋{b}")

Z = linkage(squareform(1 - S, checks=False), "average")
print("[切成幾組]")
for k in (3, 5, 7):
    lab = fcluster(Z, k, "maxclust")
    print(f"  {k} 組：各有 {sorted(Counter(lab).values(), reverse=True)} 張")
lab = fcluster(Z, 5, "maxclust")
groups = [[i for i in range(N) if lab[i] == g] for g in dict.fromkeys(lab)]
print("[5 組的內容，以及參與者替它取的名字]")
for g in groups:
    names = Counter(Counter(p[cards[i]] for i in g).most_common(1)[0][0] for p in P)
    print(f"  {'、'.join(cards[i] for i in g)}")
    print(f"     → {'、'.join(f'{n} {c}' for n, c in names.most_common(5))}")

print("[放不穩的卡片：和自己那組的平均相似度，對照次近的一組（只比兩張以上的組）]")
gap = []
for g in groups:
    for i in g:
        own = np.mean([S[i, j] for j in g if j != i]) if len(g) > 1 else 0
        other, h = max((np.mean(S[i, h]), n) for n, h in enumerate(groups) if h is not g and len(h) > 1)
        gap.append((own - other, f"{cards[i]}：自己組 {own:.2f}，「{cards[groups[h][0]]}」那組 {other:.2f}" if len(g) > 1 else f"{cards[i]}：自成一組，最近的是「{cards[groups[h][0]]}」那組 {other:.2f}"))
for _, line in sorted(gap)[:4]:
    print(f"  {line}")

OLD = {"資源管理": ["找空的會議室", "看會議室有什麼設備", "查哪間坐得下十個人", "新增會議室", "設定可以預約的時段", "回報投影機壞掉"],
       "作業": ["訂一間會議室", "訂每週固定的例會", "看我訂了哪些", "改預約的時間", "取消預約", "邀請同事加入會議"]}
NEW = {"訂會議室": ["訂一間會議室", "找空的會議室", "看會議室有什麼設備", "查哪間坐得下十個人", "訂每週固定的例會"],
       "我的預約": ["看我訂了哪些", "改預約的時間", "取消預約", "邀請同事加入會議"],
       "公司管理": ["新增會議室", "設定可以預約的時段", "新增同事帳號", "決定誰可以訂", "看會議室使用報表"],
       "方案與帳單": ["下載發票", "看本月帳單", "更新付款方式", "升級方案"]}
near = [(a, b) for a, b in combinations(cards, 2) if at(a, b) >= .5]
print(f"[和導覽對照] 至少一半的人會放在一起的卡片有 {len(near)} 對")
for name, nav, rest in (("舊導覽", OLD, "系統"), ("新導覽", NEW, "說明與協助")):
    menu = lambda c: next((m for m, v in nav.items() if c in v), rest)
    split = sorted(((a, b) for a, b in near if menu(a) != menu(b)), key=lambda x: -at(*x))
    print(f"  {name}拆開其中 {len(split)} 對，例如：" + "；".join(f"{a}（{menu(a)}）＋{b}（{menu(b)}）{at(a, b):.0%}" for a, b in split[:2]))
