"""把評估清單和八人易用性測試對起來。seen_in_test 是遇到的人數；- 代表測試任務沒有走到那裡。合成資料。"""
import csv
import sys
from statistics import mean

sys.path.insert(0, "ch06")
from interval import adjusted

rows = list(csv.DictReader(open("ch16/findings.csv", encoding="utf-8")))
listed = [r for r in rows if r["A2"]]
seen = [r for r in listed if r["seen_in_test"] not in ("0", "-")]
zero = [r for r in listed if r["seen_in_test"] == "0"]
skip = [r for r in listed if r["seen_in_test"] == "-"]
only = [r for r in rows if not r["A2"]]
sev = lambda r: mean(int(r[w]) for w in ("A2", "B2", "C2", "D2"))
names = lambda g: "、".join(r["code"] for r in g)

print(f"評估找到 {len(listed)} 項，其中")
print(f"  測試也看到   {len(seen):>2} 項  平均嚴重度 {mean(map(sev, seen)):.1f}")
print(f"  測試沒看到   {len(zero):>2} 項  平均嚴重度 {mean(map(sev, zero)):.1f}  {names(zero)}")
print(f"  測試沒走到   {len(skip):>2} 項  {names(skip)}")
print(f"只有測試看到   {len(only):>2} 項  " + "、".join(f"{r['code']}（{r['seen_in_test']}/8）" for r in only))
print(f"八人都沒遇到，真實比例的調整 Wald 區間：0%～{adjusted(0, 8)[1]:.0%}；單側 95% 上限 {1 - 0.05 ** (1 / 8):.0%}")
