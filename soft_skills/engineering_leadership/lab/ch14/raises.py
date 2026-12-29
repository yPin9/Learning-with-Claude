"""3% 的調薪預算，三種分法，各自留下什麼缺口。所有百分比都是示範用的假設。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bands import BAND, compa, groups, mean
from ellab.data import people, rows
from ellab.money import loaded_annual

NOW, BUDGET = D(2026, 12, 2), .03
score = {c["person_id"]: c["final"] for c in rows("calibration") if c["period"] == "2026H1"}
boss = {c["person_id"] for c in rows("role_changes") if c["kind"] == "接主管" and c["effective"] <= NOW}   # 宗翰七月起是主管，走另一筆預算
staff = [p for p in people(on=NOW, ic=True) if p["person_id"] not in boss]
pool = [p for p in staff if (NOW - p["hired"]).days >= 180]          # 到職不滿半年的這次不調
money = BUDGET * sum(p["monthly_salary"] for p in staff)
target = {lv: .97 * mean([p["monthly_salary"] for p in groups(NOW, lv)[1]]) for lv in ("E3", "E4")}   # 和新人差距縮到 3% 以內


def scaled(weights):
    """依權重把整筆預算分完；權重是「想給的百分比」。"""
    k = money / sum(p["monthly_salary"] * weights[p["person_id"]] for p in pool)
    return {i: w * k for i, w in weights.items()}


def shortfall(p, pay):
    """待滿兩年、評分 3 以上的人，離目標還差多少。"""
    if p["level"] not in target or (NOW - p["hired"]).days < 730 or score.get(p["person_id"], 0) < 3:
        return 0
    return max(0, target[p["level"]] - pay)


flat = scaled({p["person_id"]: 1 for p in pool})
merit = scaled({p["person_id"]: {4: 5, 3: 3}.get(score.get(p["person_id"]), 0) for p in pool})
first, left = {p["person_id"]: 0 for p in pool}, money
for p in sorted(pool, key=lambda p: (-score.get(p["person_id"], 0), compa(p))):      # 先補評分高、位置低的
    give = min(left, shortfall(p, p["monthly_salary"]))
    first[p["person_id"]], left = give / p["monthly_salary"], left - give
rest = {p["person_id"]: {4: 5, 3: 3}.get(score.get(p["person_id"]), 0) for p in pool}
k = left / sum(p["monthly_salary"] * rest[p["person_id"]] for p in pool)
gap = {i: first[i] + rest[i] * k for i in first}

if __name__ == "__main__":
    print(f"[預算] {len(staff)} 位工程師，月薪合計 {sum(p['monthly_salary'] for p in staff):,}；3% ＝ 每月 {money:,.0f}，一年連獎金與雇主負擔約 {loaded_annual(money) / 1e4:.0f} 萬")
    need = [shortfall(p, p["monthly_salary"]) for p in pool]
    print(f"[缺口] 待滿兩年、評分 3 以上，薪水比同級新人平均低 3% 以上：{sum(x > 0 for x in need)} 人，補齊要每月 {sum(need):,.0f}（預算的 {sum(need) / money:.0%}）")
    show = {"P06": "佳穎", "P10": "美玲", "P08": "書豪"}
    print("分法            " + "    ".join(show.values()) + "    用掉的預算   還有缺口的人")
    for name, plan in (("每人一樣", flat), ("只看評分", merit), ("先補缺口", gap)):
        used = sum(p["monthly_salary"] * plan[p["person_id"]] for p in pool)
        short = sum(shortfall(p, p["monthly_salary"] * (1 + plan[p["person_id"]])) > 1 for p in pool)
        print(f"{name}    " + "   ".join(f"{plan[i]:>5.1%}" for i in show) + f"      {used / money:>4.0%}        {short} 人")
    a, b = 82400 * (1 + merit["P10"]), 82400
    print(f"[一次評分的長尾] 書豪月薪 82,400。同樣是「只看評分」：3 分調 {merit['P10']:.1%}，2 分調 0%")
    print(f"  之後五年都拿一樣的 3% 調幅，少領的薪水合計 {sum((a - b) * 1.03 ** y * 14 for y in range(5)):,.0f} 元（年領 14 個月）")
