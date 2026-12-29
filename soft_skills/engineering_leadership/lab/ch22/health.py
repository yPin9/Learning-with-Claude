"""五隊健檢：人數、領域、插單與被卡住的比例。截止 2026-10-26，那天之後的事都還不知道。"""
import csv
import sys
from datetime import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import TEAMS, between, people, rows
from ellab.delivery import flow

NOW, SINCE = D(2026, 10, 26), D(2026, 4, 27)
MANAGERS = {"P05"}  # 宗翰 7/1 起是主管，人事表仍寫 E5


def engineers(team):
    return [p["person_id"] for p in people(on=NOW, team=team, ic=True) if p["person_id"] not in MANAGERS]


def areas(team=None):
    """領域清單（虛構，十月底逐隊問來的）；alone＝凌晨能獨自處理的人，含主管。"""
    with open(HERE / "areas.csv", encoding="utf-8", newline="") as f:
        out = [dict(r, alone=r["alone"].split()) for r in csv.DictReader(f)]
    known = {p["person_id"]: p["team"] for p in people(on=NOW)}
    for r in out:
        bad = [p for p in r["alone"] if known.get(p) != r["team"]]
        if bad:
            raise ValueError(f"{r['area']} 列了不在 {r['team']} 的人：{bad}")
    return [r for r in out if team is None or r["team"] == team]


if __name__ == "__main__":
    items = rows("work_items")
    print("         工程師  領域  只有一人會   插單   計畫工作被別隊卡住")
    for t in TEAMS:
        n, a, f = len(engineers(t)), areas(t), flow(t, SINCE, NOW)
        plan = [x for x in between(items, "finished", SINCE, NOW) if x["team"] == t and x["type"] != "插單"]
        stuck = [x for x in plan if x["blocked_days"] > 0]
        lone = sum(len(r["alone"]) == 1 for r in a)
        print(f"  {t}   {n:2d}     {len(a)}      {lone}         {f['interrupts']:3.0%}   {len(stuck):2d}/{len(plan)}＝{len(stuck) / len(plan):.0%}")
