"""取消會議的四週：帳面省下的，和臨時會議長回來的，一起看。"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from cost import hours, load

if __name__ == "__main__":
    ms = load()
    before = sum(hours(r["who"], r["minutes"], r["per4weeks"]) for r in ms) / 4
    after = sum(hours(r["after_who"], r["after_minutes"], r["after_per4weeks"]) for r in ms) / 4
    ws = list(csv.DictReader(open(HERE / "weeks.csv", encoding="utf-8", newline="")))
    base = sum(int(w["adhoc_hours"]) for w in ws if w["phase"] == "之前") / sum(w["phase"] == "之前" for w in ws)
    print(f"[固定會議] 每週 {before:.0f} → {after:.0f} 小時，帳面省 {before - after:.0f} 小時")
    print(f"[臨時約的會] 之前四週平均 {base:.0f} 小時（{'、'.join(w['adhoc_hours'] for w in ws if w['phase'] == '之前')}）")
    for w in ws:
        if w["phase"] == "之後":
            extra = int(w["adhoc_hours"]) - base
            print(f"  {w['week'][5:]} 那週：臨時 {w['adhoc_hours']} 小時，淨省 {before - after - extra:.0f} 小時" + (f"｜{w['note']}" if w["note"] else ""))
