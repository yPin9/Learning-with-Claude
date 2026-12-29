"""承恩的八個月：事件，以及每一段每週替別人看幾個變更。"""
import csv
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import between, rows

ev = list(csv.DictReader(open(Path(__file__).with_name("timeline.csv"), encoding="utf-8")))
assert len(ev) == 8, "事件表少了列"
prs = [p for p in rows("prs") if p["team"] == "派車隊"]
end = D(2026, 8, 3)
print("日期        距離 8/3   事件")
for e in ev:
    d = D.fromisoformat(e["date"])
    print(f"{e['date']}   {(end - d).days / 7:4.1f} 週   {e['event']}｜{e['seen']}")
print("[承恩每週替別人看的變更]")
for name, a, b in (("接手前一個月", D(2026, 1, 5), D(2026, 2, 2)), ("規則期間", D(2026, 2, 2), D(2026, 5, 8)), ("規則取消到告知離職", D(2026, 5, 8), end), ("告知後到離職", end, D(2026, 10, 1))):
    s = between(prs, "opened", a, b)
    k = sum(p["reviewer"] == "P04" for p in s)
    print(f"  {name}  每週 {k / ((b - a).days / 7):.1f} 個，占全隊 {k / len(s):.0%}")
night = lambda t: t.hour >= 20 or t.hour < 7
r = [p for p in prs if p["first_review"] and D(2026, 2, 2) <= p["first_review"] < D(2026, 7, 1)]
me, others = [p for p in r if p["reviewer"] == "P04"], [p for p in r if p["reviewer"] != "P04"]
f = lambda xs: sum(night(p["first_review"]) for p in xs) / len(xs)
print(f"[時間戳看得出來嗎] 晚上八點到早上七點之間的審查：承恩 {f(me):.0%}（{len(me)} 個），其他人 {f(others):.0%}（{len(others)} 個）")
