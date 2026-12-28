"""訂房完成率：拆成四格、加上區間，再看三種不改善體驗就讓數字變好的辦法。資料是合成的。"""
import csv
from collections import defaultdict
import numpy as np

att = defaultdict(list)
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    att[r["attempt"]].append(r)
A = []
for a in att.values():
    e = {x["event"] for x in a}
    A.append((a[0]["user"], a[0]["device"], a[0]["tenure"], "form_submit" in e, "book_success" in e, "form_error" in e))
rng = np.random.default_rng(18)


def boot(g, reps=2000):  # 以使用者為單位重抽：同一人的多次嘗試一起進出
    by = defaultdict(lambda: [0, 0])
    for u, *_, ok, _e in g:
        by[u][0] += ok; by[u][1] += 1
    m = np.array(list(by.values()))
    i = rng.integers(0, len(m), (reps, len(m)))
    s = m[i].sum(axis=1)
    return np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])


print("[四格] 訂到 ÷ 打開表單")
cells = {}
for d in ("desktop", "mobile"):
    for t in ("returning", "new"):
        g = [a for a in A if a[1] == d and a[2] == t]
        k = sum(a[4] for a in g)
        lo, hi = boot(g)
        cells[d, t] = (len(g), k / len(g))
        clean = sum(a[4] and not a[5] for a in g) / len(g)
        print(f"  {d:8}{t:10}{len(g):>5} 次  完成 {k / len(g):.1%}（{lo:.1%}–{hi:.1%}）  無錯完成 {clean:.1%}")

print("[組成改變] 每一格都不變，只讓新使用者的占比加倍")
n = {c: v[0] for c, v in cells.items()}
new = sum(v for c, v in n.items() if c[1] == "new") / len(A)
f = {c: (2 * new / new if c[1] == "new" else (1 - 2 * new) / (1 - new)) for c in n}
before = sum(n[c] * cells[c][1] for c in n) / len(A)
after = sum(n[c] * f[c] * cells[c][1] for c in n) / len(A)
print(f"  新使用者 {new:.1%} → {2 * new:.1%}，整體完成率 {before:.1%} → {after:.1%}")

print("[不改善體驗，讓完成率變好看]")
def show(name, g):
    k = sum(a[4] for a in g)
    print(f"  {name}：{k / len(g):.1%}，訂到 {k} 次")
show("現況", A)
show("把「打開表單」改成按下送出才記", [a for a in A if a[3]])
show("手機版下架，請大家用電腦", [a for a in A if a[1] == "desktop"])
show("只對回訪使用者開放表單", [a for a in A if a[2] == "returning"])
