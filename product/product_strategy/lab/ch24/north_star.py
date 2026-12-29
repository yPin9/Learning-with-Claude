"""三個候選北極星：歷史、和月費一起長的程度、和半年後留存的關係、改定義能差多少。"""
from star import AHEAD, WEEKS, healthy, panel
from pslib import data
from pslib.fmt import pct, table

u = panel(); show = ["2025-12", "2026-02", "2026-05", "2026-08", "2026-12"]
t = u.groupby("month").agg(甲=("healthy", "size"), 乙=("healthy", "sum"), 丙=("manager_logins", "sum")); t["月費"] = data.mrr_matrix().sum()
print("[歷史] 甲＝付費客戶數、乙＝健康客戶數、丙＝主管登入次數")
table([[m, *[f"{t.at[m, k]:,.0f}" for k in t.columns], pct(t.at[m, "乙"] / t.at[m, "甲"], 0)] for m in show], ["", "甲", "乙", "丙", "月費", "乙÷甲"])
g = lambda k, a, b: f"{t.at[b, k] / t.at[a, k] - 1:+.0%}"
for a, b in (("2026-02", "2026-05"), ("2026-05", "2026-12")): print(f"  {a} → {b}：" + "、".join(f"{k} {g(k, a, b)}" for k in t.columns))
v, d = t.corr()["月費"], t.diff().corr()["月費"]
print("[和月費的相關係數] 每月的數字：" + "、".join(f"{k} {v[k]:.2f}" for k in "甲乙丙") + "；每月的變動：" + "、".join(f"{k} {d[k]:.2f}" for k in "甲乙丙"))

w = u[u.kept.notna()].copy(); w["kept"] = w.kept.astype(float); share = w.healthy.mean(); w["busy"] = w.manager_logins.rank(method="first", ascending=False) <= round(share * len(w))
print(f"[半年後還在] 每家客戶的每個月各算一次，共 {len(w):,} 筆；丙取登入最多的 {share:.0%}，人數和乙一樣多")
rows = [["全部", f"{len(w):,}", pct(w.kept.mean(), 0), "", "", ""]] + [[s, f"{len(x):,}", pct(x.kept.mean(), 0), pct(x.kept[x.healthy].mean(), 0), pct(x.kept[~x.healthy].mean(), 0), f"{(x.kept[x.healthy].mean() - x.kept[~x.healthy].mean()) * 100:+.0f}"] for s in data.SEGMENTS for x in [w[w.segment == s]]]
rows[0][3:] = [pct(w.kept[w.healthy].mean(), 0), pct(w.kept[~w.healthy].mean(), 0), f"{(w.kept[w.healthy].mean() - w.kept[~w.healthy].mean()) * 100:+.0f}"]
table(rows, ["", "筆數", "還在", "乙：健康", "乙：不健康", "差（點）"])
print(f"  丙：登入多的 {pct(w.kept[w.busy].mean(), 0)}、登入少的 {pct(w.kept[~w.busy].mean(), 0)}")

last = u[u.month == data.LAST]; print(f"[同一個月、同一批客戶，只改定義] {data.LAST}，付費客戶 {len(last)} 家")
table([[f"至少 {k} 週", *[f"{int(healthy(last, k, s).sum())}" for s in (0, .5, .7)]] for k in (1, 2, 3, 4)], ["", "有人看過", "過半看過", "七成看過"])
try: healthy(last, 5); raise SystemExit("門檻 5 週應該要被擋下來")
except ValueError as e: print(f"[邊界] 門檻設 5 週：{e}")
