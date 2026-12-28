"""先把全部畫好再開發，稿子會放多久？一場五天的設計衝刺花多少？"""
import csv

QUOTA, DAY = 30, 8_000                  # 本課的例子：一季可排 30 人日；工程一人日 NT$8,000（案例設定）
B = {r["id"]: (float(r["effort_days"]), r["title"]) for r in csv.DictReader(open("data/backlog.csv", encoding="utf-8"))}
total = sum(d for d, _ in B.values())
print(f"[一次畫完全部] backlog {len(B)} 項，開發 {total:.0f} 人日，一季 {QUOTA} 人日，要 {total / QUOTA:.1f} 季")
used, done = 0, 0
for d in sorted(d for d, _ in B.values()):   # 從最小的開始排，一季內能做的項數最多
    if used + d > QUOTA: break
    used, done = used + d, done + 1
print(f"  就算專挑最小的做，這一季最多做 {done} 項，至少 {len(B) - done} 項的稿子會放超過一季")

people, days = 7, 5
print(f"[五天的設計衝刺] {people} 人 × {days} 天 = {people * days} 人日，NT${people * days * DAY:,}")
for k in ("BL-01", "BL-06", "BL-02"):
    d, t = B[k]
    print(f"  {k} {t}：開發 {d:.0f} 人日，NT${d * DAY:,.0f}")
small = 3 * 2
print(f"[縮小版] 3 人 × 2 天 = {small} 人日；只驗一個假設，NT${small * DAY:,}")
