"""停用 v1 的三種計畫，一週一週模擬。所有機率都是作者假設，只比較計畫之間的順序。"""
import random
import sys

sys.path.insert(0, ".")
from ch19.who_breaks import V1
from sdlab import case
from sdlab.stats import mean, table

MAIL = {"1": .02, "0": .0}               # 每週看到公告就去改的機率：聯絡得到／聯絡不到
SHARED_FROM, SHARED = 12, .06            # SDK 與 ERP 外掛第 12 週有新版，之後每週升級的機率
NOTICE = .5                              # 一次停電測試，還在用的店有多少會發現並來找我們
AFTER = .15                              # 找來之後，每週改完的機率
BROWNOUTS = (26, 30, 34, 38)             # 第幾週各停幾小時：避開六月與十一月檔期


def run(shared, brownouts, seed, weeks=60):
    rng = random.Random(seed); left = [dict(a, found=False) for a in V1]; tickets, trail = 0, {}
    for w in range(1, weeks + 1):
        if w in brownouts:
            for a in left:
                if rng.random() < NOTICE: tickets += not a["found"]; a["found"] = True
        def moves(a):
            p = MAIL[a["reachable_contact"]] + (AFTER if a["found"] else 0)
            if shared and w >= SHARED_FROM and a["client"] != "自寫": p += SHARED
            return rng.random() < p
        left = [a for a in left if not moves(a)]
        trail[w] = (len(left), sum(int(a["monthly_fee"]) for a in left))
    return trail, tickets


def main():
    rows = []
    for name, shared, b in (("甲 只發公告（D10 的做法）", False, ()), ("乙 加上 SDK 與外掛改版", True, ()), ("丙 再加四次停電測試", True, BROWNOUTS)):
        R = [run(shared, b, case.SEED + s) for s in range(20)]
        rows.append((name, *(f"{mean([t[w][0] for t, _ in R]):.0f}" for w in (13, 26, 39, 52)), f"{mean([t[52][1] for t, _ in R]) / 1e4:.0f} 萬", f"{mean([k for _, k in R]):.0f}"))
    print(f"[還在用 v1 的家數，起點 {len(V1)}；20 個種子平均]")
    table(rows, ["計畫", "13 週", "26 週", "39 週", "52 週", "52 週時的月費", "停電引來的客服單"], right=range(1, 7))


if __name__ == "__main__": main()
