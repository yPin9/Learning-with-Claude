"""最早哪一週就看得出來？每週把當時看得到的一般客戶合起來，算第 8 週還在用的比例與 95% 區間（調整 Wald）。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch06"))
from ci import ci
from pslib import data
from pslib.fmt import table

u = data.load("launch_attendance"); u["cal"] = u.start_week + u.weeks_since; LINE = .5; first = {}
def seen(week, k, src):
    x = u[(u.source == src) & (u.weeks_since == k) & (u.cal <= week)]; return int(x.active_stores.sum()), int(x.started.sum())
def state(a, n): lo, hi = ci(a, n); return "低於門檻" if hi < LINE else "高於門檻" if lo > LINE else "還分不出來"
out = []
for w in range(9, 26):
    row = [f"第 {w} 週"]
    for src in ("試用名單", "一般"):
        a, n = seen(w, 8, src)
        if not n: row += ["—", "—"]; continue
        lo, hi = ci(a, n); s = state(a, n); row += [f"{a}/{n}＝{a / n:.0%}（{lo:.0%}–{hi:.0%}）", s]; first.setdefault((src, s), w)
    if w <= 14 or w in (17, 21, 25): out.append(row)
print(f"[第 8 週還在用，門檻 {LINE:.0%}] 站在每一週，只用當時看得到的資料"); table(out, ["", "試用名單", "判讀", "一般客戶", "判讀"])
w = first.get(("一般", "低於門檻")); print(f"[最早分得出來] 一般客戶第 {w} 週就低於門檻；報告寫在第 25 週" if w else "[最早分得出來] 到最後都分不出來")
def day(line): return next((w for w in range(9, 26) for a, n in [seen(w, 8, "一般")] if n and ci(a, n)[1] < line), None)
print("[門檻換一個數字] 一般客戶最早在第幾週低於門檻：" + "、".join(f"{x:.0%} → {'到第 25 週都分不出來' if day(x) is None else f'第 {day(x)} 週'}" for x in (.6, .5, .45, .4, .35)))
lo, hi = ci(30, 60); print(f"[修好之後要看幾家] 60 家裡有 30 家第 8 週還在用：{lo:.0%}–{hi:.0%}；修之前是 {108 / 306:.0%}")
