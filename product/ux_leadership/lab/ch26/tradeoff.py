"""BL-01（一句話訂房）的 25 人日，換成別的能做什麼？只比客服單，不是排序的答案。"""
import csv
from itertools import combinations

QUOTA, FEE = 30, 12_000                       # 本課的例子：一季可排 30 人日；案例設定的平均月費
B = {r["id"]: r for r in csv.DictReader(open("data/backlog.csv", encoding="utf-8"))}
UX = [r["ux_id"] for r in csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")) if r["ux_id"] != "NA"]
days = {k: int(r["effort_days"]) for k, r in B.items()}
tickets = {k: sum(u in r["ux_ids"].split() for u in UX) for k, r in B.items()}
nlb = days["BL-01"]
print(f"[BL-01] {nlb} 人日，占一季 {QUOTA} 人日的 {nlb / QUOTA:.0%}；相關客服單 {tickets['BL-01']} 張")
pool = [k for k in B if tickets[k]]
best = max((c for n in range(1, len(pool) + 1) for c in combinations(pool, n) if sum(days[k] for k in c) <= nlb),
           key=lambda c: (sum(tickets[k] for k in c), -sum(days[k] for k in c)))
print(f"[同樣 {nlb} 人日] 最多可以處理 {sum(tickets[k] for k in best)} / {len(UX)} 張 UX 客服單背後的問題，用 {sum(days[k] for k in best)} 人日")
for k in best:
    print(f"  {k} {B[k]['title']}｜{days[k]} 人日｜{tickets[k]} 張")
print(f"[兩家客戶] 照平均月費，一年 {2 * FEE * 12:,} 元；標案、解約條件、對方到底聽到什麼，目前都沒有紀錄")
print("[先問清楚再承諾]")
for name, d in (("探索：和兩家客戶各談一次＋人工假裝 AI 試兩天", 5), ("BL-06 查空檔與替代時段（NLB 也要用）", days["BL-06"])):
    print(f"  {name}｜{d} 人日｜占一季 {d / QUOTA:.0%}")
