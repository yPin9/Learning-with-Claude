"""11/9 那一週試在製品上限：先看有沒有真的執行，再談有沒有效。"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import between, rows
from ellab.delivery import wip

LIMIT = 8
plan = [x for x in rows("work_items") if x["team"] == "派車隊" and x["type"] != "插單"]
print(f"派車隊的計畫工作；上限 {LIMIT} 件從 11/9 開始\n一週起日  每天平均在手上  新開始  做完")
for d in (D(2026, 10, 19), D(2026, 10, 26), D(2026, 11, 2), D(2026, 11, 9), D(2026, 11, 16)):
    e = d + timedelta(weeks=1)
    daily = [wip(plan, d + timedelta(days=i)) for i in range(5)]
    mark = f"  ← 五天裡有 {sum(x > LIMIT for x in daily)} 天超過上限" if d >= D(2026, 11, 9) else ""
    print(f"  {d:%m-%d}      {sum(daily) / 5:4.1f}          {len(between(plan, 'started', d, e))}      {len(between(plan, 'finished', d, e))}{mark}")
