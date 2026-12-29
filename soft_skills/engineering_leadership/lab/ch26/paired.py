"""司機隊收掉目標之後看什麼：每一個數字旁邊放一個會跟它拉扯的。"""
from unpack import D, END, H1, T2, batches, between, deploys, hours, median, rows, weeks

prs = [p for p in rows("prs") if p["team"] == "司機隊"]
items = [x for x in rows("work_items") if x["team"] == "司機隊"]
sv = [x for x in rows("survey") if x["team"] == "司機隊"]
ask = lambda q, qs: [int(x[q]) for x in sv if x["quarter"] in qs]


def col(a, b, qs):
    p, d, w = between(prs, "deployed", a, b), deploys("司機隊", a, b), between(items, "finished", a, b)
    bad = sum(any(x["failed"] for x in g) for g in batches(d))
    q3, q7 = ask("q3", qs), ask("q7", qs)
    return [f"{median(hours(x['merged'], x['deployed']) for x in p):.0f} 小時", f"{bad}/{len(batches(d))} 批", f"{len(w) / weeks(a, b):.1f} 件",
            f"{sum(x['est_days'] for x in w) / weeks(a, b):.0f} 人日", f"{sum(q7) / len(q7):.1f}（{len(q7)} 份）", f"{sum(q3) / len(q3):.1f}（{len(q3)} 份）"]


names = ["合併後多久到使用者手上", "其中出問題的批次", "每週完成的工作", "　換算成估計人日", "問卷：工具不擋路", "問卷：說壞消息不吃虧"]
for n, x, y in zip(names, col(H1, T2, ("2026Q1", "2026Q2")), col(T2, END, ("2026Q3", "2026Q4"))):
    print(f"  {n:　<12}{x:>10} → {y}")
