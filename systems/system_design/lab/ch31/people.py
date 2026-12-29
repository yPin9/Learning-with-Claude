"""技術清單裡，幾個人真的會維護？"""
import sys

sys.path.insert(0, ".")
from sdlab import costs

T = costs.read("tech.csv"); few = [t for t in T if int(t["maintainers_inside"]) <= 1]
print(f"用過的技術 {len(T)} 項；會維護的人只有 1 位或沒有的 {len(few)} 項：")
for t in few: print(f"  {t['name']}：{t['maintainers_inside']} 人，用在{t['used_by']}，{t['since']} 起")
