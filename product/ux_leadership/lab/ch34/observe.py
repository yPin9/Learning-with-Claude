"""不靠問卷，從既有資料找得到的成熟度痕跡。"""
import csv
from collections import Counter, defaultdict
read = lambda n: list(csv.DictReader(open(f"data/{n}.csv", encoding="utf-8")))

t = [r for r in read("support_tickets") if r["ux_id"] != "NA"]
by = defaultdict(Counter)
for r in t:
    by[r["date"][:7]][r["ux_id"]] += 1
months = sorted(by)
print("[同樣的問題有沒有一直回來] UX 客服單")
for m in months:
    print(f"  {m}  {sum(by[m].values()):>3} 張，{len(by[m])} 種問題，前三名 {'、'.join(f'{k}×{n}' for k, n in by[m].most_common(3))}")
every = sorted(set.intersection(*(set(by[m]) for m in months)))
print(f"  三個月都出現的問題：{len(every)} 種，占全部 UX 客服單 {sum(by[m][k] for m in months for k in every) / len(t):.0%}")

b = read("backlog")
days = Counter()
for r in b:
    days[r["type"]] += int(r["effort_days"])
print("[工作放在哪裡] backlog 14 項的人日")
print("  " + "　".join(f"{k} {v}" for k, v in days.most_common()))
listed = {u for r in b for u in r["ux_ids"].split()}
print(f"  18 個已知的 UX 問題，{len(listed)} 個已經在 backlog 上；backlog 的欄位：{'、'.join(b[0])}")
print("  沒有「證據」欄，也沒有「上線後要看哪個指標」欄")
