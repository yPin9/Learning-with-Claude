"""一對一要花多少時間，以及它實際被排到一天的哪裡。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T1, T2, hours, people, rows

print("[行事曆] 一對一        場數   小時   18 點以後開始")
label = {"2026-01-12": "剛接派車隊", "2026-05-11": "四個月後", "2026-10-12": "工程總監"}
for w, name in label.items():
    x = [r for r in rows("calendar") if r["week"] == w and r["category"] == "一對一"]
    print(f"  {w} {name:<6} {len(x):4d}   {sum(hours(r['start'], r['end']) for r in x):4.1f}   {sum(r['start'].hour >= 18 for r in x)}")
print("[試算] 每場另加前後各 5 分鐘")
team = len(people(on=T1, team="派車隊", ic=True))
org = len(people(on=T2, ic=True))
for name, n, mins, weeks in ((f"主管：{team} 人，每週 30 分", team, 30, 1), (f"主管：{team} 人，每兩週 45 分", team, 45, 2), ("總監：5 位主管，每週 45 分", 5, 45, 1), (f"總監：{org} 位工程師，每季 30 分", org, 30, 13)):
    print(f"  {name}  → 每週 {n * (mins + 10) / 60 / weeks:.1f} 小時")
