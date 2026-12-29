"""帶內位置與薪資壓縮：7 月 1 日你剛當總監時，如果打開這張表會看到什麼。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T2, people, rows

BAND = {l["level"]: l for l in rows("ladder")}
who = lambda p: p["name"] if p["name"].startswith("同事") else f"{p['name']}（{p['person_id']}）"
years = lambda p, on: (on - p["hired"]).days / 365.25
mean = lambda xs: sum(xs) / len(xs)


def compa(p):
    """帶內位置＝月薪 ÷ 薪資帶中點。1.00 就在中點。"""
    return p["monthly_salary"] / BAND[p["level"]]["band_mid"]


def groups(on, level):
    """同一職級裡，待滿兩年的人與到職不滿一年的人。"""
    ps = [p for p in people(on=on, ic=True) if p["level"] == level]
    return [p for p in ps if years(p, on) >= 2], [p for p in ps if years(p, on) < 1]


if __name__ == "__main__":
    ps = sorted(people(on=T2, ic=True), key=compa)
    print(f"[2026-07-01] {len(ps)} 位工程師的帶內位置：最低 {compa(ps[0]):.2f}，中間 {compa(ps[len(ps) // 2]):.2f}，最高 {compa(ps[-1]):.2f}")
    print("位置最低的五位")
    for p in ps[:5]:
        b = BAND[p["level"]]
        print(f"  {compa(p):.2f}  {who(p)}  {p['level']}  月薪 {p['monthly_salary']:,}（帶 {b['band_low']:,}～{b['band_high']:,}）")
    gone = [p for p in ps if p["left"] and p["left"] < D(2027, 1, 1)]
    print(f"下半年自願離職的工程師 {len(gone)} 位，帶內位置排在倒數第 " + "、".join(str(ps.index(p) + 1) for p in gone))
    now = D(2026, 12, 2)
    print("[2026-12-02] 同一職級，舊人和新人")
    for lv in ("E3", "E4"):
        old, new = groups(now, lv)
        o, n = [p["monthly_salary"] for p in old], [p["monthly_salary"] for p in new]
        print(f"  {lv}  待滿兩年 {len(o)} 人，平均 {mean(o):,.0f}，最高 {max(o):,}｜不滿一年 {len(n)} 人，平均 {mean(n):,.0f}，最低 {min(n):,}（新人平均高 {mean(n) / mean(o) - 1:.1%}）")
    new = [p for lv in ("E3", "E4") for p in groups(now, lv)[1]]
    print(f"  今年錄取的 {len(new)} 位，帶內位置平均 {mean([compa(p) for p in new]):.2f}")
    cy, gt = (next(p for p in rows("people") if p["name"] == n) for n in ("承恩", "冠廷"))
    print(f"[兩級之間] 承恩 E5 {cy['monthly_salary']:,}；冠廷 E4 {gt['monthly_salary']:,}；相差 {cy['monthly_salary'] / gt['monthly_salary'] - 1:.1%}，兩級的中點相差 {BAND['E5']['band_mid'] / BAND['E4']['band_mid'] - 1:.0%}")
