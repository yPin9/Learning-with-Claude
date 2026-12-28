"""從四週事件算體驗 SLI、錯誤預算，以及預算花在哪裡。資料是合成的。"""
import csv
from collections import Counter, defaultdict
from statistics import quantiles

att = defaultdict(list)
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    att[r["attempt"]].append(r)
A = list(att.values())
names = lambda a: [x["event"] for x in a]
sent = [a for a in A if "form_submit" in names(a)]
ok = lambda a: "book_success" in names(a)
secs = lambda a: int(a[-1]["t_seconds"])

print("[同一段時間，三種說法]")
submits = sum(names(a).count("form_submit") for a in A)
replies = sum(names(a).count("form_error") + names(a).count("book_success") for a in A)
print(f"  伺服器：送出 {submits} 次，有結果 {replies} 次 = {replies / submits:.1%}（{submits - replies} 次沒有下文）")
print(f"  使用者：送出過表單的 {len(sent)} 次嘗試，最後訂到 {sum(map(ok, sent))} 次 = {sum(map(ok, sent)) / len(sent):.1%}")
print(f"  使用者：打開過表單的 {len(A)} 次嘗試，最後訂到 {sum(map(ok, A)) / len(A):.1%}")

codes = Counter(x["detail"] for a in A for x in a if x["event"] == "form_error")
print(f"  每一次送出：被拒絕 {sum(codes.values()) / submits:.1%}，其中時段衝突（E-4090）占全部送出的 {codes['E-4090'] / submits:.1%}")

print("[時間]")
t = [secs(a) for a in A if ok(a)]
print(f"  訂到的人，從打開到訂到：p50 {quantiles(t, n=4)[1]:.0f} 秒、p75 {quantiles(t, n=4)[2]:.0f} 秒")
for lim in (60, 120, 180):
    print(f"  送出過的嘗試裡，{lim} 秒內訂到：{sum(ok(a) and secs(a) <= lim for a in sent) / len(sent):.1%}")

SLO = 0.75
print(f"[錯誤預算] SLI＝送出過表單的嘗試，最後訂到；SLO {SLO:.0%}，四週")
budget, spent = (1 - SLO) * len(sent), [a for a in sent if not ok(a)]
print(f"  預算 {budget:.0f} 次，用掉 {len(spent)} 次 = {len(spent) / budget:.0%}")
last = Counter(next((x["detail"] for x in reversed(a) if x["event"] == "form_error"), "沒有錯誤紀錄") for a in spent)
print("  用在哪裡（最後一個錯誤）：" + "、".join(f"{k} {v} 次（{v / len(spent):.0%}）" for k, v in last.most_common()))
for d in ("desktop", "mobile"):
    g = [a for a in sent if a[0]["device"] == d]
    print(f"  {d}：{sum(map(ok, g)) / len(g):.1%}（{len(g)} 次）")

print("[告警該看多長]")
def rates(key):
    g = defaultdict(list)
    for a in sent: g[key(a[0]["date"])].append(ok(a))
    return [sum(v) / len(v) for v in g.values()], len(sent) / len(g)
for label, key in (("每天", lambda d: d), ("每週", lambda d: (int(d[8:]) - 2) // 7)):
    r, n = rates(key)
    print(f"  {label}（平均 {n:.0f} 次）：最低 {min(r):.1%}、最高 {max(r):.1%}，低於 {SLO:.0%} 有 {sum(x < SLO for x in r)}／{len(r)}")
