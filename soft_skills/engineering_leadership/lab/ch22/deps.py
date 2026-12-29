"""誰在等誰：件數與天數。期間 2026-04-27～10-25 完成的工作，共 26 週。"""
from datetime import datetime

from health import NOW, SINCE, TEAMS, between, rows
from ellab.stats import bootstrap, median

done = between(rows("work_items"), "finished", SINCE, NOW)
stuck = [x for x in done if x["blocked_days"] > 0]
print("列＝在等的隊，欄＝被等的隊；件數（累計等了幾個工作天）")
print("          " + "  ".join(f"{t:　<5}" for t in TEAMS))
for a in TEAMS:
    cells = []
    for b in TEAMS:
        q = [x["blocked_days"] for x in stuck if x["team"] == a and x["waiting_on"] == b]
        cells.append(f"{len(q):2d}（{sum(q):3.0f}）" if q else "   ·   ")
    print(f"  {a}  " + "   ".join(cells))
plan = [x for x in done if x["team"] == "帳務隊" and x["type"] != "插單"]
for name, q in (("卡過", [x for x in plan if x["blocked_days"] > 0]), ("沒卡", [x for x in plan if x["blocked_days"] == 0])):
    print(f"[帳務隊的計畫工作] {name} {len(q)} 件｜估計 {median(x['est_days'] for x in q):.1f} 人日｜開始到完成 {median((x['finished'] - x['started']).days for x in q):.0f} 天（中位數）")
print("[同樣去找一個隊幫忙，等多久] 中位數工作天，2025-07-01 起")
long = [x for x in between(rows("work_items"), "finished", datetime(2025, 7, 1), NOW) if x["blocked_days"] > 0]
for name, asker, plat in (("帳務隊找平台隊", True, True), ("別隊找平台隊", False, True), ("帳務隊找其他隊", True, False), ("別隊找其他隊", False, False)):
    q = [x["blocked_days"] for x in long if (x["team"] == "帳務隊") == asker and (x["waiting_on"] == "平台隊") == plat]
    lo, hi = bootstrap(q)
    print(f"  {name:　<8}{len(q):4d} 件  {median(q):.1f} 天（{lo:.1f}～{hi:.1f}）")
