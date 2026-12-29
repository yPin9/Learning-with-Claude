"""會議的帳：人 × 時間 × 平均時薪，再看過去八週做了幾個決定。

時薪用三種角色的平均，不用個人薪資：小型會議只要標出價錢，減一減就猜得到某個人的薪水。
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import finance, people
from ellab.money import loaded_annual

HOURS = 1900                                    # 假設：一年實際上班的小時
DAY = datetime(2026, 11, 16)


def rates():
    def avg(ic):
        ps = people(on=DAY, ic=ic)
        return sum(loaded_annual(p["monthly_salary"]) for p in ps) / len(ps) / HOURS
    return avg(False), avg(True), loaded_annual(finance()["avg_monthly_salary_non_engineering"]) / HOURS


def load():
    out = []
    for r in csv.DictReader(open(HERE / "meetings.csv", encoding="utf-8", newline="")):
        for k in ("minutes", "per4weeks", "managers", "engineers", "others", "talked", "decisions", "after_per4weeks"): r[k] = int(r[k])
        r["who"] = (r["managers"], r["engineers"], r["others"])
        r["after_who"] = tuple(int(x[1:]) for x in r["after_people"].split())
        r["after_minutes"] = 30 if r["after"].startswith("30 分鐘") else r["minutes"]
        out.append(r)
    if not out: raise ValueError("沒有任何會議")
    return out


def hours(who, minutes, times): return sum(who) * minutes / 60 * times
def money(who, minutes, times, rate): return sum(n * r for n, r in zip(who, rate)) * minutes / 60 * times


if __name__ == "__main__":
    rate, ms = rates(), load()
    print(f"[平均時薪，含雇主負擔] 主管 {rate[0]:,.0f}、工程師 {rate[1]:,.0f}、其他部門 {rate[2]:,.0f} 元（一年 {HOURS} 小時是假設）")
    print("[固定會議] 一場｜每四週的人時｜一年｜說過話的／到場的｜八週內的決定")
    for r in sorted(ms, key=lambda r: -hours(r["who"], r["minutes"], r["per4weeks"])):
        n = sum(r["who"])
        print(f"  {r['name']}（{r['kind']}）{money(r['who'], r['minutes'], 1, rate):,.0f} 元｜{hours(r['who'], r['minutes'], r['per4weeks']):.0f} 小時｜{money(r['who'], r['minutes'], r['per4weeks'] * 13, rate) / 1e4:.0f} 萬｜{r['talked']}／{n}｜{r['decisions']}")
    h = sum(hours(r["who"], r["minutes"], r["per4weeks"]) for r in ms); m = sum(money(r["who"], r["minutes"], r["per4weeks"] * 13, rate) for r in ms)
    print(f"[合計] 每四週 {h:.0f} 小時，一年 {m / 1e4:.0f} 萬；其中「同步」占 {sum(hours(r['who'], r['minutes'], r['per4weeks']) for r in ms if r['kind'] == '同步') / h:.0%}")
