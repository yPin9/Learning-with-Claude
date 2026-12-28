"""出錯之後，使用者還訂得到嗎？依「第一次錯誤」分組（合成資料）。"""
import csv
from collections import defaultdict
from statistics import median

att = defaultdict(list)
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    att[r["attempt"]].append(r)
names = lambda a: [e["event"] for e in a]
print("第一次錯誤     嘗試   直接離開   最後訂到   訂到的人多花的秒數（中位數）")
for code in ("E-4012", "E-4090"):
    g = [a for a in att.values() if next((e["detail"] for e in a if e["event"] == "form_error"), "") == code]
    left = sum(names(a).count("form_submit") == 1 for a in g)
    ok = [a for a in g if "book_success" in names(a)]
    extra = [int(a[-1]["t_seconds"]) - int(next(e["t_seconds"] for e in a if e["event"] == "form_error")) for a in ok]
    print(f"{code}       {len(g):>5}   {left / len(g):>7.1%}   {len(ok) / len(g):>7.1%}   {median(extra):.0f}")
hit = [a for a in att.values() if any(e["detail"] == "E-4090" for e in a)]
lost = sum("book_success" not in names(a) for a in hit)
print(f"遇過 E-4090 的嘗試 {len(hit)} 次，占打開表單的 {len(hit) / len(att):.1%}；其中 {lost} 次最後沒訂到")
