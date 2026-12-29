"""3 月 12 日你說「速度可以再快一點」。去看那天查得到的紀錄，這句話站不站得住。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T1, between, hours, people, rows
from ellab.stats import bootstrap, median

TALK = D(2026, 3, 12)
prs = [p for p in between(rows("prs"), "opened", T1, TALK) if p["team"] == "派車隊" and p["merged"] and p["merged"] < TALK]
print(f"[派車隊 {T1:%m-%d}～{TALK:%m-%d}] 變更數   寫（小時）   審查到合併   （中位數）")
for who in people(on=TALK, team="派車隊", ic=True):
    x = [p for p in prs if p["author"] == who["person_id"]]
    print(f"  {who['name']}{len(x):16d} {median(hours(p['first_commit'], p['opened']) for p in x):10.0f} {median(hours(p['first_review'], p['merged']) for p in x):12.0f}")
write = lambda own: [hours(p["first_commit"], p["opened"]) for p in prs if (p["author"] == "P07") == own]
for name, w in (("俊傑", write(True)), ("其他六位", write(False))):
    lo, hi = bootstrap(w)
    print(f"  {name}寫的時間中位數 {median(w):.0f} 小時（95% 區間 {lo:.0f}～{hi:.0f}，{len(w)} 個變更）")
s = [r["score"] for r in rows("reviews") if r["person_id"] == "P07" and r["period"] == "2025H2" and r["rater_role"] == "manager"]
print(f"  手上最近一次考績（2025 下半年，家豪評）平均 {sum(s) / len(s):.1f} 分")
