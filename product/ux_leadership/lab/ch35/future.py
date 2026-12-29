"""切法不能只對過去的問題好看：拿 backlog 的 14 項再算一次，並列出每種切法新增的共管檔案與設計師覆蓋。"""
import csv
import sys
sys.path.insert(0, "ch35")
from touch import FILES, TOUCH
from cuts import CUTS, w

FEATURE = {  # 沒有 UX 編號的功能要動哪些元件：作者的估計
    "BL-01": ["book.html", "book.js", "api:訂房"],
    "BL-09": ["book.js", "mine.js", "upgrade.html", "api:訂房", "api:取消"],
    "BL-14": ["upgrade.html", "api:訂房", "api:取消"],
}
rows = list(csv.DictReader(open("data/backlog.csv", encoding="utf-8")))
total = sum(int(r["effort_days"]) for r in rows)
comps = lambda r: FEATURE.get(r["id"]) or [c for u in r["ux_ids"].split() for c in TOUCH[u]]
print(w("切法", 24) + "backlog 要跨隊的項目   人日")
for name, f in CUTS:
    cross = [r for r in rows if len(set().union(*(f(c) for c in comps(r)))) > 1]
    d = sum(int(r["effort_days"]) for r in cross)
    print(f"{w(name, 24)}{len(cross):>6} / {len(rows)}{d:>16} / {total}（{d / total:.0%}）  {' '.join(r['id'][3:] for r in cross)}")
print("\n同一個檔案有兩隊以上在改（共管）")
for name, f in CUTS:
    own = {}
    for c, path in FILES.items():
        if name[:2] in ("D ", "A＋") and c.startswith("nav"): path = "（新的共用導覽檔）"
        own.setdefault(path, set()).update(f(c))
    both = {p: t for p, t in own.items() if len(t) > 1}
    print(f"{w(name, 24)}" + ("、".join(f"{p.split('/')[-1]}（{len(t)} 隊）" for p, t in both.items()) or "沒有"))
