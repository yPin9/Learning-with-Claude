"""一週的實驗看得出什麼？先看派車隊平常每週自己會晃多少。"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import REVIEW_DAY, TEAMS, between, rows
from ellab.delivery import wip

items = [x for x in rows("work_items") if x["team"] == "派車隊"]
start, end = REVIEW_DAY, D(2026, 11, 2)
weeks = [start + timedelta(weeks=i) for i in range((end - start).days // 7)]
done = [len([x for x in between(items, "finished", w, w + timedelta(weeks=1)) if x["type"] != "插單"]) for w in weeks]
hot = [len([x for x in between(items, "started", w, w + timedelta(weeks=1)) if x["type"] == "插單"]) for w in weeks]
load = [np.mean([wip(items, w + timedelta(days=d)) for d in range(5)]) for w in weeks]
print(f"[2/2～11/1，{len(weeks)} 週]  平均｜標準差｜最少～最多")
for name, v in (("做完的計畫工作（件）", done), ("新來的插單（件）", hot), ("在製品（件）", load)):
    print(f"  {name:<10} {np.mean(v):5.1f}｜{np.std(v, ddof=1):4.1f}｜{min(v):.0f}～{max(v):.0f}")
r = np.random.default_rng(23)
print("完成數真的多兩成時，前後各看幾週，有多少機會看到「變多了」？（從上面的週資料重抽；沒有改善時的誤報在括號）")
base = np.array(done, float)
for n in (1, 4, 8, 12):
    a = r.choice(base, (20000, n)).mean(1); b = r.choice(base, (20000, n)).mean(1)
    print(f"  {n:2d} 週  看到變多至少一成：{np.mean(b * 1.2 >= a * 1.1):.0%}（{np.mean(b >= a * 1.1):.0%}）")
now = D(2026, 10, 30)
print("[10/30 還在手上的工作] 門檻＝該隊第三季以來，計畫工作 85% 能在幾天內做完")
for t in TEAMS:
    mine = [x for x in rows("work_items") if x["team"] == t]
    p85 = np.percentile([(x["finished"] - x["started"]).days for x in between(mine, "finished", D(2026, 7, 1), now) if x["type"] != "插單"], 85)
    open_ = [x for x in mine if x["started"] <= now and (x["finished"] is None or x["finished"] > now)]
    old = [f"{x['item_id']} {(now - x['started']).days} 天" for x in open_ if (now - x["started"]).days > p85]
    print(f"  {t}  手上 {len(open_):2d} 件｜門檻 {p85:.0f} 天｜超過的：{'、'.join(old) or '沒有'}")
