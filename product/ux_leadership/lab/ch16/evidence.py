"""打分數之前，先把頻率與後果的證據查出來。客服單是合成資料，每張成本 NT$180 是課程假設。"""
import csv

rows = list(csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")))
for ux in ("UX-02", "UX-07", "UX-16", "UX-18"):
    g = [r for r in rows if r["ux_id"] == ux]
    mins = sum(int(r["handle_minutes"]) for r in g)
    print(f"{ux}  {len(g):>2} 張，來自 {len({r['tenant'] for r in g}):>2} 家租戶，處理 {mins:>3} 分鐘，約 NT${len(g) * 180:,}")
