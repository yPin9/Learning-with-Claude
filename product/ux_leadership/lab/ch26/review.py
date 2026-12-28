"""一場評審的 20 則留言（合成）。用法：uv run python ch26/review.py quiz | who | [檔案.csv]"""
import csv
import sys
from collections import Counter

args = sys.argv[1:]
path = next((a for a in args if a.endswith(".csv")), "ch26/comments.csv")
R = list(csv.DictReader(open(path, encoding="utf-8")))
KINDS = ("目標", "證據", "限制", "猜測", "偏好")

if "quiz" in args:                       # 只印留言，先自己分類再對答案
    for r in R:
        print(f"{r['id']}  {r['role']}：{r['comment']}")
    sys.exit()

print(f"[哪一種留言改變了設計] 共 {len(R)} 則")
print("  種類｜則數｜會後改了設計")
for k in KINDS:
    rows = [r for r in R if r["kind"] == k]
    print(f"  {k}｜{len(rows)}｜{sum(int(r['changed']) for r in rows)}")
print("[誰的留言改變了設計]")
n, c = Counter(r["role"] for r in R), Counter(r["role"] for r in R if r["changed"] == "1")
for role, k in sorted(n.items(), key=lambda x: (-c[x[0]] / x[1], -x[1])):
    print(f"  {role}｜{k} 則，改了 {c[role]} 則")
print("[沒有得到處理的目標與證據]")
for r in R:
    if r["kind"] in ("目標", "證據") and r["changed"] == "0":
        print(f"  {r['id']} {r['role']}：{r['comment']}")
