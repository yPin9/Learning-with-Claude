"""樹狀測試的分析：第一下點對、直接找到、最後找到，附 95% 調整 Wald 區間。"""
import csv
from collections import Counter
from math import sqrt

R = list(csv.DictReader(open("ch10/tree_test.csv", encoding="utf-8")))


def wald(x, n):
    p, m = (x + 2) / (n + 4), n + 4
    d = 1.96 * sqrt(p * (1 - p) / m)
    return f"{max(0, p - d):.0%}–{min(1, p + d):.0%}"


print("任務                        樹  第一下點對       直接找到  最後找到")
for task in dict.fromkeys(r["task"] for r in R):
    for tree in ("舊", "新"):
        g = [r for r in R if r["task"] == task and r["tree"] == tree]
        n, hit = len(g), sum(r["first_click"] == r["correct_menu"] for r in g)
        name = task if tree == "舊" else ""
        pad = 28 - sum(2 if ord(c) > 255 else 1 for c in name)
        print(f"{name}{' ' * pad}{tree}  {hit / n:4.0%}（{wald(hit, n)}）{'':2}{sum(int(r['direct']) for r in g) / n:5.0%}  {sum(int(r['success']) for r in g) / n:7.0%}")
print("[新導覽裡，第一下點錯的人去了哪裡]")
for task in dict.fromkeys(r["task"] for r in R):
    w = Counter(r["first_click"] for r in R if r["task"] == task and r["tree"] == "新" and r["first_click"] != r["correct_menu"])
    if sum(w.values()) >= 10:
        print(f"  {task}：{'、'.join(f'{m} {c} 人' for m, c in w.most_common())}")
