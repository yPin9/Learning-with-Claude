"""利息 ÷ 本金排序，再把每個輸入各自在 ±50% 內亂動，看名次站不站得住。"""
import csv
from collections import defaultdict
import numpy as np
from interest import DEBT, days, tickets

ITEMS = [b for b in DEBT if b not in ("BL-08", "BL-12")]  # 期限與倫理，不進公式
cost = np.array([days(b) for b in ITEMS], float)
tick = np.array([tickets(b) / 3 for b in ITEMS])
hits = defaultdict(set)
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    if r["event"] == "form_error":
        for b in {"E-4012": ("BL-02", "BL-03"), "E-4090": ("BL-02", "BL-06")}[r["detail"]]: hits[b].add(r["attempt"])
seen = np.array([len(hits[b]) for b in ITEMS], float)
place = lambda x: (-x).argsort(kind="stable").argsort(kind="stable") + 1

a, c = tick / cost, seen / cost
print("[同一份 backlog，兩種利息]")
print("  項目   人日  每月客服單  每人日   名次 │ 四週受阻嘗試  每人日   名次")
for i, b in enumerate(ITEMS):
    right = f"{seen[i]:>8.0f}  {c[i]:>8.0f}  {place(c)[i]:>5}" if seen[i] else f"{'沒有記錄':>5}         —      —"
    print(f"  {b} {cost[i]:>4.0f}  {tick[i]:>8.1f}  {a[i]:>7.2f}  {place(a)[i]:>4}  │ {right}")

rng = np.random.default_rng(23)
R = 20000
jig = lambda: rng.uniform(0.5, 1.5, (R, len(ITEMS)))
score = tick * jig() / (cost * jig())
P = np.argsort(np.argsort(-score, axis=1), axis=1) + 1
print(f"[敏感度] 客服單與人日各自在 ±50% 內亂動 {R} 次（用左邊那一欄）")
print("  項目   原本名次   90% 的時候落在   進前三名")
for i in np.argsort(-a, kind="stable"):
    lo, hi = np.percentile(P[:, i], [5, 95])
    print(f"  {ITEMS[i]}  {place(a)[i]:>5}       第 {lo:.0f}～{hi:.0f} 名        {(P[:, i] <= 3).mean():>4.0%}")
o = np.argsort(-a, kind="stable")
print("[相鄰兩名，順序不變的比例]  " + "、".join(f"{ITEMS[x][3:]}>{ITEMS[y][3:]} {(score[:, x] > score[:, y]).mean():.0%}" for x, y in zip(o[:-1], o[1:])))
