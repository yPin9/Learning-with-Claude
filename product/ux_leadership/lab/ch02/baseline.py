"""預約系統的體驗現況：四份合成資料各算一次，加上案例設定的金額。"""
import csv
from collections import Counter, defaultdict
from statistics import mean, median
read = lambda n: list(csv.DictReader(open(f"data/{n}.csv", encoding="utf-8")))

print("[漏斗] 2026-11-02 起四週的工作日")
att = defaultdict(list)
for r in read("events"):
    att[r["attempt"]].append(r)
has = lambda a, e: any(x["event"] == e for x in a)
A = list(att.values())
opened, sent, ok = len(A), sum(has(a, "form_submit") for a in A), sum(has(a, "book_success") for a in A)
err = sum(has(a, "form_error") for a in A)
print(f"  打開表單 {opened} → 送出 {sent}（{sent / opened:.1%}）→ 訂到 {ok}（{ok / opened:.1%}）；遇過錯誤 {err}（占送出者 {err / sent:.1%}）")
for key in ("device", "tenure"):
    for v in sorted({a[0][key] for a in A}):
        g = [a for a in A if a[0][key] == v]
        print(f"  {v:10} {len(g):>5} 次，訂到 {sum(has(a, 'book_success') for a in g) / len(g):.1%}")
codes = Counter(x["detail"] for a in A for x in a if x["event"] == "form_error")
print("  錯誤代碼", dict(codes))
sec = [a[-1]["t_seconds"] for a in A if has(a, "book_success")]
print(f"  訂到的人花的時間：中位數 {median(map(int, sec)):.0f} 秒")

print("[易用性測試] 現行版，8 位參與者")
s = [r for r in read("usability_sessions") if r["version"] == "v1"]
for t in ("T1", "T2", "T3", "T4"):
    g = [r for r in s if r["task"] == t]
    print(f"  {t} 完成 {sum(int(r['success']) for r in g)}/8，出錯合計 {sum(int(r['errors']) for r in g)} 次")

print("[SUS] 現行版，20 份問卷")
score = lambda r: 2.5 * sum((int(r[f"q{k}"]) - 1) if k % 2 else (5 - int(r[f"q{k}"])) for k in range(1, 11))
v1 = [score(r) for r in read("sus") if r["version"] == "v1"]
print(f"  平均 {mean(v1):.1f}，最低 {min(v1):.1f}，最高 {max(v1):.1f}")

print("[客服單] 2026-09～11")
t = read("support_tickets")
ux = [r for r in t if r["ux_id"] != "NA"]
print(f"  {len(t)} 張，UX 問題造成 {len(ux)} 張；前三名 {Counter(r['ux_id'] for r in ux).most_common(3)}")
print(f"  UX 客服單成本：{len(ux)} × NT$180 ÷ 3 個月 = 每月 NT${len(ux) * 180 / 3:,.0f}")

print("[生意] 案例設定（虛構）")
mrr = 400 * 12000
print(f"  MRR NT${mrr:,}；月流失 1.5% = 每月 {400 * 0.015:.0f} 家、NT${mrr * 0.015:,.0f}")
