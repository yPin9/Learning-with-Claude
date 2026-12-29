"""凍結招募：省下的錢一樣，走的是誰不一樣。離開的人用抽籤決定，領域清單來自 Ch 22。"""
import csv
import itertools
from pathlib import Path

from money34 import T3, W, loaded_annual, people

AREAS = [dict(r, alone=r["alone"].split()) for r in csv.DictReader(open(Path(__file__).parents[1] / "ch22/areas.csv", encoding="utf-8"))]
STAFF = [p for p in people(on=T3) if p["level"][0] == "E" and p["person_id"] != "P05"]   # 31 位工程師；宗翰是主管


def after(gone):
    """這些人走了：幾塊領域沒有人能獨自處理、幾塊剩一個人、最少的一隊剩幾位工程師。"""
    left = [[x for x in a["alone"] if x not in gone] for a in AREAS]
    size = {}
    for p in STAFF:
        size[p["team"]] = size.get(p["team"], 0) + (p["person_id"] not in gone)
    return sum(not x for x in left), sum(len(x) == 1 for x in left), min(size.values())


if __name__ == "__main__":
    print(f"[現在] {len(STAFF)} 位工程師，{len(AREAS)} 塊領域；沒有人會 {after(())[0]} 塊，只有一人會 {after(())[1]} 塊")
    ids = [p["person_id"] for p in STAFF]
    for k in (1, 2, 3):
        combos = [after(c) for c in itertools.combinations(ids, k)]
        n = len(combos)
        print(f"  隨機走 {k} 位（{n:,} 種）：至少一塊沒有人會 {sum(c[0] > 0 for c in combos)/n:.0%}｜只剩一人會的，平均 {sum(c[1] for c in combos)/n:.1f} 塊｜有一隊剩不到 4 位工程師 {sum(c[2] < 4 for c in combos)/n:.0%}")
    pay = sorted(loaded_annual(p["monthly_salary"]) / W for p in STAFF)
    trio = [sum(c) for c in itertools.combinations(pay, 3)]
    print(f"  走 3 位省下的錢：一年 {min(trio):.0f}～{max(trio):.0f} 萬")
    print("[同樣省三個人，兩種走法]")
    for tag, gone in (("甲", ("P19", "P25", "P31")), ("乙", ("P13", "P23", "P34"))):
        z, o, s = after(gone)
        print(f"  {tag}：{'、'.join(gone)}｜一年省 {sum(loaded_annual(p['monthly_salary']) for p in STAFF if p['person_id'] in gone)/W:.0f} 萬｜沒有人會 {z} 塊、只剩一人 {o} 塊")
