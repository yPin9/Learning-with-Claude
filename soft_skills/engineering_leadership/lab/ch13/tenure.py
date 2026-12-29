"""年資、職級與工作：這家公司的人是怎麼升上去的，以及工作撐得起多少位資深。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime as D
from ellab.data import T2, people, rows
from ellab.money import loaded_annual

band = {l["level"]: l for l in rows("ladder")}
ic = people(on=T2, ic=True)
years = lambda p: (T2 - p["hired"]).days / 365.25
print(f"[2026-07-01] {len(ic)} 位工程師（不含主管）")
for lv in ("E2", "E3", "E4", "E5"):
    ys = sorted(years(p) for p in ic if p["level"] == lv)
    old = [y for y in ys if y >= 1]
    note = f"；另有 {len(ys) - len(old)} 位到職不滿一年，由外面以這一級錄取" if len(old) < len(ys) else ""
    print(f"  {lv}  {len(ys):>2} 人  年資 {old[0]:.1f}～{old[-1]:.1f} 年{note}")

big = [i for i in rows("work_items") if i["started"] and D(2026, 1, 1) <= i["started"] < T2 and i["est_days"] >= 15]
senior = [p for p in ic if p["level"] in ("E4", "E5")]
move = [p for p in ic if p["level"] == "E3" and years(p) >= 3]
extra = sum(loaded_annual(max(0, band["E4"]["band_low"] - p["monthly_salary"])) for p in move)
print("[如果滿三年就升 E4]")
print(f"  升 {len(move)} 人，資深以上從 {len(senior)} 人變成 {len(senior) + len(move)} 人（全體的 {len(senior) / len(ic):.0%} → {(len(senior) + len(move)) / len(ic):.0%}）")
print(f"  薪水補到 E4 薪資帶下緣，每年多 {extra / 1e4:.0f} 萬")
print(f"  上半年開工、估計 15 天以上的工作有 {len(big)} 件：每位資深以上分到 {len(big) / len(senior):.1f} 件 → {len(big) / (len(senior) + len(move)):.1f} 件")
