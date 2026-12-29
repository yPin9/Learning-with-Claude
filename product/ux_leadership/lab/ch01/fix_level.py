"""把客服單依「要在哪一層做決定才修得掉」分組。分層是本課作者的判斷，不是資料裡的欄位。"""
import csv
from collections import Counter
LEVEL = {
    "UX-02": "畫面", "UX-03": "畫面＋API 合約", "UX-04": "畫面", "UX-05": "畫面", "UX-07": "畫面＋API 合約", "UX-09": "畫面",
    "UX-01": "產品（用詞與結構）", "UX-15": "產品（營收取捨）",
    "UX-10": "架構（缺查空檔的 API）", "UX-12": "架構（元件怎麼做）",
}
rows = list(csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")))
ux = [r for r in rows if r["ux_id"] != "NA"]
n, m = Counter(), Counter()
for r in ux:
    n[LEVEL[r["ux_id"]]] += 1
    m[LEVEL[r["ux_id"]]] += int(r["handle_minutes"])
print(f"客服單 {len(rows)} 張，其中 {len(ux)} 張（{len(ux) / len(rows):.0%}）由 UX 問題造成")
for k, c in n.most_common():
    print(f"  {c:>3} 張 {c / len(ux):>4.0%}  {m[k]:>5} 分鐘  {k}")
