"""把 18 個 UX 問題依「主要需要哪一種專長才改得好」分類，用客服單加權。分類是本課作者的判斷。"""
import csv
from collections import Counter, defaultdict
NEED = {
    "UX-01": "研究與資訊架構", "UX-16": "內容設計", "UX-03": "內容設計", "UX-18": "內容設計",
    "UX-02": "互動設計", "UX-04": "互動設計", "UX-05": "互動設計", "UX-07": "互動設計", "UX-09": "互動設計", "UX-10": "互動設計", "UX-17": "互動設計",
    "UX-08": "視覺設計", "UX-11": "視覺設計",
    "UX-06": "設計系統與無障礙", "UX-12": "設計系統與無障礙",
    "UX-13": "前端工程（不是設計職缺）", "UX-14": "前端工程（不是設計職缺）", "UX-15": "產品決定（請誰都沒用）",
}
t = Counter(r["ux_id"] for r in csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")) if r["ux_id"] != "NA")
g = defaultdict(list)
for ux, s in NEED.items():
    g[s].append(ux)
total = sum(t.values())
for s, ids in sorted(g.items(), key=lambda x: -sum(t[u] for u in x[1])):
    n = sum(t[u] for u in ids)
    print(f"{n:>4} 張 {n / total:>4.0%}  {len(ids)} 個問題  {s}：{' '.join(sorted(ids))}")
