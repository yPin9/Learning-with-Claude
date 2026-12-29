"""同樣要少 9 位工程師，用不同的標準挑，會挑到什麼樣的一群人。只印整群的樣子，不印是誰。"""
import random

from base38 import *
from ellab.data import rows

CAL = {c["person_id"]: c for c in rows("calibration") if c["period"] == "2026H1"}
AWAY = {p["person_id"] for p in STAFF if p["work_mode"] == "remote" or p["leave_days_2026h1"]}
N, ROUNDS = 9, 1000
END = datetime(2027, 6, 11)
rng = random.Random(38)
KEYS = {
    "月薪最高的先走": lambda p: -p["monthly_salary"],
    "最晚到職的先走": lambda p: -p["hired"].timestamp(),
    "會前的提案等第最低": lambda p: CAL[p["person_id"]]["proposed"],
    "會後的等第最低": lambda p: CAL[p["person_id"]]["final"],
    "抽籤（對照）": lambda p: 0,
}


def look(key, pool):
    """同分的用抽籤決定，重複很多次取平均。"""
    out = [0.0] * 5
    for _ in range(ROUNDS):
        gone = sorted(pool, key=lambda p: (key(p), rng.random()))[:N]
        ids = {p["person_id"] for p in gone}
        empty = after(ids)[0]
        new = (len(ids & AWAY), empty, empty > 0, sum(years_of_service(p["hired"], END) for p in gone) / N, sum(loaded_annual(p["monthly_salary"]) for p in gone) / W)
        out = [a + b / ROUNDS for a, b in zip(out, new)]
    return out


if __name__ == "__main__":
    rated = [p for p in STAFF if p["person_id"] in CAL]
    print(f"[母體] {len(STAFF)} 位工程師，遠端或上半年請過長假 {len(AWAY)} 位（{len(AWAY)/len(STAFF):.0%}）；其中 {len(rated)} 位有上半年等第，{len(AWAY & {p['person_id'] for p in rated})} 位是這一群")
    print(f"  挑 {N} 位的標準           挑中幾位遠端或長假   沒有人會的領域   平均年資   一年少付")
    for name, key in KEYS.items():
        a = look(key, rated if "等第" in name else STAFF)
        print(f"  {name:<12}  {a[0]:.1f} 位（{a[0]/N:.0%}）｜{a[1]:.1f} 塊｜{a[3]:.1f} 年｜{a[4]:,.0f} 萬")
    low = lambda k: {i for i in CAL if CAL[i][k] <= 2} & {p["person_id"] for p in rated}
    a, b = low("proposed"), low("final")
    print(f"[等第 2 分的人] 會前 {len(a)} 位，其中遠端或長假 {len(a & AWAY)} 位；會後 {len(b)} 位，其中 {len(b & AWAY)} 位")
