"""事件資料知道「哪裡掉」，但沒送出就離開的人留下的紀錄長得一模一樣。"""
import csv
from collections import Counter, defaultdict
att = defaultdict(list)
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    att[r["attempt"]].append(r)
A = list(att.values())
has = lambda a, e: any(x["event"] == e for x in a)
print("[哪裡掉] 兩道關卡的通過率")
for d in ("desktop", "mobile"):
    g = [a for a in A if a[0]["device"] == d]
    s = [a for a in g if has(a, "form_submit")]
    print(f"  {d:8} 打開→送出 {len(s) / len(g):.1%}   送出→訂到 {sum(has(a, 'book_success') for a in s) / len(s):.1%}")
gone = [a for a in A if not has(a, "form_submit")]
shape = Counter(tuple((x["event"], x["detail"], x["t_seconds"]) for x in a) for a in gone)
print(f"[為什麼] 沒送出就離開的 {len(gone)} 次嘗試，留下 {len(shape)} 種紀錄")
for k, n in shape.items():
    print(f"  {n} 次：{k}")
print("  隨手抽三筆：")
for a in gone[:3]:
    print("   ", ",".join(a[0].values()))
