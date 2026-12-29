"""兩家公司、兩種價格的賽局：從「忠誠客戶」和「會比價的客戶」算出報酬矩陣，找誰都不想自己改變的格子。數字是假設。"""
import sys
from itertools import product
HIGH, LOW, P = 1000, 700, ("維持", "降價")                 # 每店每月毛利（元）


def payoff(me, you, loyal, contested, bonus=0):
    """會比價的人去便宜的那家，一樣就各半；bonus 是每搶到一店另外賺的錢（例如順便賣掉的薪資模組）。單位萬元／月。"""
    share = .5 if me == you else 1 if me == "降價" else 0; won = contested * share
    return ((loyal + won) * (HIGH if me == "維持" else LOW) + won * bonus) / 1e4


def matrix(ours, theirs, contested, bonus=0): return {(a, b): (payoff(a, b, ours, contested), payoff(b, a, theirs, contested, bonus)) for a, b in product(P, P)}
def stable(m):
    """穩定點：給定對方的選擇，自己換一個不會更好。兩邊都成立才算。"""
    o = {"維持": "降價", "降價": "維持"}; return [(a, b) for a, b in m if m[a, b][0] >= m[o[a], b][0] and m[a, b][1] >= m[a, o[b]][1]]
def show(name, m, who="乙"):
    print(name)
    for a in P: print(f"  我們{a}　" + "　".join(f"{who}{b}（{m[a, b][0]:.1f}，{m[a, b][1]:.1f}）" for b in P))
    print("  穩定點：" + ("、".join(f"我們{a}／{who}{b}" for a, b in stable(m)) or "沒有"))


assert stable({("維持", "維持"): (3, 3), ("維持", "降價"): (0, 5), ("降價", "維持"): (5, 0), ("降價", "降價"): (1, 1)}) == [("降價", "降價")], "找穩定點的程式壞了"
print("[報酬] 每格是（我們，對手）每月毛利，萬元；兩家各 500 店忠誠客戶，維持價一店賺 1,000、降價賺 700")
for con, name in ((100, "會比價的 100 店"), (600, "會比價的 600 店"), (1000, "會比價的 1,000 店")): show(f"[{name}，占全部 {con / (1000 + con):.0%}]", matrix(500, 500, con))
show("[乙比較小] 我們 500 店忠誠、乙 100 店，會比價的 300 店", matrix(500, 100, 300))
show("[對手是人資套裝甲] 忠誠 500 對 500，會比價的 100 店；甲每搶到一店另賺 3,000 元", matrix(500, 500, 100, 3000), "甲")
own = lambda c: matrix(500, 500, c); cut = next(c for c in range(1, 5000) if own(c)["降價", "維持"][0] > own(c)["維持", "維持"][0]); follow = next(c for c in range(1, 5000) if own(c)["降價", "降價"][0] > own(c)["維持", "降價"][0])
print(f"[兩條分界] 會比價的店超過全部的 {follow / (1000 + follow):.0%}，對手降了我們才該跟；超過 {cut / (1000 + cut):.0%}，才值得自己先降")
m = matrix(500, 500, 1000); gain, lose = m["降價", "維持"][0] - m["維持", "維持"][0], m["維持", "維持"][0] - m["降價", "降價"][0]
k = next((k for k in range(1, 13) if gain * k > lose * (12 - k)), None); print(f"[不只玩一次] 會比價的 1,000 店：先降的每月多賺 {gain:.1f} 萬，對方跟上之後每月少賺 {lose:.1f} 萬；一年要划算，對方得過 {k} 個月才跟上" if k else "一年內怎麼樣都不划算")
if not stable(matrix(500, 500, 100)): sys.exit("第一種情況應該要有穩定點")
