"""把 27 件等平台隊的工作逐件讀過，分原因。reason 與 hands_on（平台隊真正動手的人日）是虛構的人工標記。"""
import csv
from collections import defaultdict

from health import HERE, NOW, SINCE, between, rows


def waits():
    items = {x["item_id"]: x for x in between(rows("work_items"), "finished", SINCE, NOW) if x["team"] == "帳務隊" and x["waiting_on"] == "平台隊"}
    with open(HERE / "waits.csv", encoding="utf-8", newline="") as f:
        tags = list(csv.DictReader(f))
    if {t["item_id"] for t in tags} != set(items) or len(tags) != len(items):
        raise ValueError("標記和資料對不上：每一件都要標，而且只標一次")
    return [dict(reason=t["reason"], hands=float(t["hands_on"]), days=items[t["item_id"]]["blocked_days"]) for t in tags]


if __name__ == "__main__":
    g = defaultdict(list)
    for w in waits():
        g[w["reason"]].append(w)
    print("原因          件數  等了幾天  平台隊動手幾天")
    for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])):
        print(f"  {k:　<7}{len(v):3d}   {sum(w['days'] for w in v):5.0f}    {sum(w['hands'] for w in v):5.1f}")
    a = [w for v in g.values() for w in v]
    print(f"  {'合計':　<7}{len(a):3d}   {sum(w['days'] for w in a):5.0f}    {sum(w['hands'] for w in a):5.1f}")
