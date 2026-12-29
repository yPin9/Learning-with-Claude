"""一筆債的利息：派車隊部署壞掉之後，退回要靠人手工做。次數與分鐘來自資料，其餘每個參數都是假設。"""
import sys
from datetime import datetime as D
from pathlib import Path

from scipy.stats import chi2

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import T3, between, people, rows
from ellab.money import annual_cost
from ellab.stats import median

FAILS = [d["recovery_min"] for d in between(rows("deploys"), "deployed", D(2026, 1, 1), D(2027, 1, 1)) if d["team"] == "派車隊" and d["failed"]]
BIG = [i for i in rows("incidents") if i["team"] == "派車隊" and i["trigger"] == "部署" and i["severity"] == 1]
YEARS = 1.5  # incidents.csv 涵蓋 2025-07 到 2026-12
DAY = annual_cost(T3)[0] / len(people(on=T3)) / 220 / 1e4  # 一個人日幾萬元；一年 220 個工作天是假設

#          低     中     高
P = {
    "本金（人日）":           (70, 45, 30),
    "每次退回綁住幾個人":     (2, 3, 4),
    "每次事後收拾（人日）":   (.25, .5, 1.0),
    "大停擺一年幾次":         (.2, len(BIG) / YEARS, 1.5),
    "大停擺內部收拾（人日）": (15, 30, 60),
    "還了之後少掉幾成":       (.5, .7, .8),
}


def saved(p):
    """還清之後一年省下幾個人日。"""
    small = sum(FAILS) / 60 / 8 * p["每次退回綁住幾個人"] + len(FAILS) * p["每次事後收拾（人日）"]
    big = p["大停擺一年幾次"] * p["大停擺內部收拾（人日）"]
    return small, big, (small + big) * p["還了之後少掉幾成"]


def case(j):
    return {k: v[j] for k, v in P.items()}


if __name__ == "__main__":
    print(f"[資料] 派車隊 2026 年部署失敗 {len(FAILS)} 次；恢復時間中位數 {median(FAILS):.0f} 分鐘，最長 {max(FAILS)} 分鐘，15 分鐘內 {sum(x <= 15 for x in FAILS)} 次")
    n = len(BIG)
    print(f"[資料] 部署造成的一級事故：18 個月 {n} 次（{BIG[0]['incident_id']}）。一年 {n / YEARS:.1f} 次，95% 區間 {chi2.ppf(.025, 2 * n) / 2 / YEARS:.2f}～{chi2.ppf(.975, 2 * n + 2) / 2 / YEARS:.1f}")
    print(f"[換算] 一個人日約 {DAY * 1e4:,.0f} 元")
    print("          平常的失敗   大停擺   一年省下         本金           幾個月回本")
    for j, name in enumerate(("低", "中", "高")):
        p = case(j); s, b, y = saved(p); c = p["本金（人日）"]
        print(f"  {name}      {s:4.0f} 人日   {b:4.0f} 人日   {y:3.0f} 人日＝{y * DAY:3.0f} 萬   {c} 人日＝{c * DAY:2.0f} 萬   {c / y * 12:4.0f}")
    print("[一次只動一個，其他放中間] 幾個月回本")
    base = case(1)
    for k, v in P.items():
        lo, hi = (({**base, k: v[j]}) for j in (0, 2))
        f = lambda p: p["本金（人日）"] / saved(p)[2] * 12
        print(f"  {k:　<12}{v[0]:5.3g} → {f(lo):3.0f} 個月   {v[2]:5.3g} → {f(hi):3.0f} 個月")
    p = case(1); c = p["本金（人日）"] * DAY
    for name, j in (("中", 1), ("低", 0)):
        q = case(j); s, b, y = saved(q); gap = q["本金（人日）"] * DAY - 2 * y * DAY
        print(f"[兩年內打平] {name}的情況" + (f"還差 {gap:.0f} 萬；每次大停擺要另外讓公司少收 {gap / (2 * q['大停擺一年幾次'] * q['還了之後少掉幾成']):.0f} 萬" if gap > 0 else f"已經打平，多出 {-gap:.0f} 萬，不必算任何客戶損失"))
