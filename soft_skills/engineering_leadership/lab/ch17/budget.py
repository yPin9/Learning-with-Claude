"""補哪一級？一個人的年成本與團隊薪資的變化（薪資是虛構的，雇主負擔 18% 是假設）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.money import loaded_annual

wan = lambda x: loaded_annual(x) / 1e4
band = {r["level"]: r for r in rows("ladder")}
left = next(p for p in rows("people") if p["person_id"] == "P04")["monthly_salary"]
print(f"承恩（E5）年成本 {wan(left):.0f} 萬")
for lv in ("E3", "E4", "E5"):
    b = band[lv]
    print(f"  補 {lv}：薪資帶 {b['band_low']:,}～{b['band_high']:,}｜年成本 {wan(b['band_low']):.0f}～{wan(b['band_high']):.0f} 萬｜中位和承恩差 {wan(b['band_mid']) - wan(left):+.0f} 萬")
new = [p for p in rows("people") if p["person_id"] in ("P40", "P42")]
total = sum(wan(p["monthly_salary"]) for p in new)
print("後來到職：" + "、".join(f"{p['name']} {p['level']} {wan(p['monthly_salary']):.0f} 萬" for p in new) + f"｜合計 {total:.0f} 萬，比承恩多 {total - wan(left):.0f} 萬")
