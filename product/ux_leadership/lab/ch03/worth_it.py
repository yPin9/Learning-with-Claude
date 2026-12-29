"""研究值不值得：至少要有多大機會改變決定，研究才划算。
簡化模型：研究結果是「別做」時，省下整筆開發成本；不計延後上線的損失與做對的收益。"""
import csv
DAY = 8000       # 案例設定：工程一人日 NT$8,000；研究的人日也用同一個數字估
STUDY_DAYS = 5   # 假設：招募 1、訪談 6 人 2、整理與報告 2
rows = [r for r in csv.DictReader(open("data/backlog.csv", encoding="utf-8"))]
print(f"一次小型研究：{STUDY_DAYS} 人日 = NT${STUDY_DAYS * DAY:,}")
for r in sorted(rows, key=lambda r: -int(r["effort_days"])):
    d = int(r["effort_days"])
    p = STUDY_DAYS / d
    print(f"  {r['id']}  {d:>3} 人日  NT${d * DAY:>7,}  " + (f"至少 {p:>4.0%} 的機會改變決定" if p < 1 else "研究不比直接做便宜  ") + f"  {r['title']}")
