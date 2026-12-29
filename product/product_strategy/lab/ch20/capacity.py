"""兩套動作搶同一群工程師：把 16 個候選項目標上「哪一套動作需要它」，看一季 78 人週怎麼分。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import table, wan
from pslib import unit

USE = {"業務帶動": [1, 2, 3, 13, 14], "產品帶動": [4, 5], "兩邊共用": [7, 11, 15], "其他": [6, 8, 9, 10, 12, 16]}   # 本章的分類，作者判斷
r = data.load("roadmap"); r["no"] = r.item_id.str[3:].astype(int)
seen = sorted(x for v in USE.values() for x in v)
if seen != sorted(r.no): sys.exit(f"分類和 roadmap 對不上：{sorted(set(seen) ^ set(r.no))}")
print(f"[一季 {data.CAPACITY} 人週] 每一套動作要的人週，低／中／高估"); rows = []
for k, v in USE.items():
    q = r[r.no.isin(v)]; rows.append([k, len(q), *[int(q[f"weeks_{x}"].sum()) for x in ("low", "mid", "high")], f"{q.weeks_mid.sum() / data.CAPACITY:.0%}"])
rows.append(["合計", len(r), *[int(r[f"weeks_{x}"].sum()) for x in ("low", "mid", "high")], f"{r.weeks_mid.sum() / data.CAPACITY:.0%}"]); table(rows, ["", "項目", "低", "中", "高", "占一季"])
for k in list(USE)[:3]: print(f"  {k}：" + "、".join(r[r.no.isin(USE[k])].title))
s, both = r[r.no.isin(USE["業務帶動"])], r[r.no.isin(USE["兩邊共用"])]
for name, col in (("中估", "weeks_mid"), ("高估", "weeks_high")):
    left = data.CAPACITY - s[col].sum() - both[col].sum(); need = r[r.no.isin(USE["產品帶動"])][col].sum()
    print(f"  照{name}先做業務承諾與共用維運：" + (f"剩 {left} 人週給產品帶動，需要 {need}" if left >= 0 else f"已經超出 {-left} 人週，產品帶動要的 {need} 一週都沒有"))
z = unit.snapshot(); f = data.load("finance_monthly"); f = f[f.month >= "2026-01"]
print("[兩套動作各養著誰] " + "；".join(f"{n}：{sum(z[x]['n'] for x in q)} 家、月費 {wan(sum(z[x]['mrr'] for x in q))}" for n, q in (("連鎖", ["連鎖"]), ("單店、多店、診所", ["單店", "多店", "診所"]))))
print(f"[獲客支出占收入] 2026 年：{unit.spend('2026-01', data.LAST) / 1e4:,.0f} 萬 ÷ 月費合計 {f.mrr.sum() / 1e4:,.0f} 萬 ＝ {unit.spend('2026-01', data.LAST) / f.mrr.sum():.0%}")
