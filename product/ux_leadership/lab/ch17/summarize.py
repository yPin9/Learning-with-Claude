"""彙整觀察紀錄表：完成率與區間、時間、協助、問題 × 參與者。
用法：uv run python ch17/summarize.py [紀錄表.csv] [問題表.csv]；不給參數就用合成的 v1 八人資料。"""
import csv
import math
import sys
from itertools import combinations
from statistics import mean

from scipy import stats

sys.path.insert(0, "ch06")
from interval import adjusted

read = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))
rows = [r for r in read(sys.argv[1] if len(sys.argv) > 1 else "ch17/observed_v1.csv") if r["success"] != ""]
defs = {r["code"]: r for r in read(sys.argv[2] if len(sys.argv) > 2 else "ch17/problems_v1.csv")}
if not rows:
    sys.exit("紀錄表還是空的：success 欄填 1 或 0 之後再跑一次")
bad = [f"{r['participant']}-{r['task']}" for r in rows if r["success"] == "1" and int(r["assist"] or 0) >= 2]
if bad:
    sys.exit(f"協助 2 級以上不能記成功，請改這幾格：{'、'.join(bad)}")
people = list(dict.fromkeys(r["participant"] for r in rows))
pct = lambda ci: f"{ci[0]:.0%}～{ci[1]:.0%}"

print("[任務] 完成＝沒有靠 2 級以上的協助；秒數只算完成的人")
for t in dict.fromkeys(r["task"] for r in rows):
    g = [r for r in rows if r["task"] == t]
    ok = [r for r in g if r["success"] == "1"]
    sec = [int(r["seconds"]) for r in ok]
    time = "—"
    if len(sec) > 1:
        logs = [math.log(s) for s in sec]
        half = stats.t.ppf(0.975, len(sec) - 1) * stats.sem(logs)
        time = f"{math.exp(mean(logs)):.0f} 秒（{math.exp(mean(logs) - half):.0f}～{math.exp(mean(logs) + half):.0f}），算術平均 {mean(sec):.0f}"
    helped = sum(int(r["assist"] or 0) >= 2 for r in g)
    print(f"  {t}  完成 {len(ok)}/{len(g)}（{pct(adjusted(len(ok), len(g)))}）  靠協助 {helped} 人  出錯 {sum(int(r['errors'] or 0) for r in g):>2} 次  {time}")

hit = {c: {r["participant"] for r in rows if c in r["problems"].split(";")} for c in defs}
print("[問題 × 參與者] ● 遇到、· 沒遇到")
print("     " + " ".join(people) + "  人數  嚴重度")
for c in sorted(defs, key=lambda c: (-len(hit[c]) * int(defs[c]["severity"]), c)):
    print(f"  {c}  " + " ".join(f"{'●' if p in hit[c] else '·':<{len(p)}}" for p in people) + f"   {len(hit[c])}/{len(people)}    {defs[c]['severity']}   {defs[c]['behavior']}")
if len(people) > 5:
    n = [sum(bool(hit[c] & set(s)) for c in defs) for s in combinations(people, 5)]
    print(f"[如果只測 5 人] {len(n)} 種組合，看得到的問題平均 {mean(n):.1f}/{len(defs)}，最少 {min(n)}、最多 {max(n)}")
