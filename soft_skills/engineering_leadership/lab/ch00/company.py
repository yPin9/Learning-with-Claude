"""案例公司在三個時點的樣子：人、薪資成本、現金。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T1, T2, T3, TEAMS, finance, people
from ellab.money import annual_cost, runway_months

print("[工程組織] 含主管的人數")
print("              " + "".join(f"{t}  " for t in ["管理", *TEAMS]) + "合計")
for label, day in (("2026-01-05", T1), ("2026-07-01", T2), ("2027-01-04", T3)):
    n = [len(people(on=day, team=t)) for t in ["管理", *TEAMS]]
    print(f"  {label}  " + "".join(f"{x:>4}    " for x in n) + f"{sum(n)}")

f = finance()
eng, other_people, other = annual_cost(T3)
total = eng + other_people + other
print("[錢] 2026-12-31（虛構）")
print(f"  客戶 {f['customers']} 家，年度經常性收入 {f['arr'] / 1e6:.1f} 百萬；2024、2025、2026 年成長 " + "、".join(f"{v:.0%}" for v in f["arr_growth_yoy"].values()))
print(f"  年成本 {total / 1e6:.1f} 百萬 = 工程人力 {eng / 1e6:.1f} + 其他部門人力 {other_people / 1e6:.1f} + 其他 {other / 1e6:.1f}")
print(f"  現金 {f['cash'] / 1e6:.0f} 百萬，每月淨流出 {(total - f['arr']) / 12e6:.1f} 百萬，還能撐 {runway_months(f['cash'], f['arr'], total):.1f} 個月")
print(f"  董事會要求 {f['board_ask']['deadline']} 前回到 {f['board_ask']['min_runway_months']} 個月以上")
