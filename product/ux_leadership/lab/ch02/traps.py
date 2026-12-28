"""同一份事件資料，換個定義就得到不同的故事。"""
import csv
from collections import defaultdict
from statistics import median
att = defaultdict(list)
for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
    att[r["attempt"]].append(r)
A = list(att.values())
has = lambda a, e: any(x["event"] == e for x in a)
ok = [a for a in A if has(a, "book_success")]
sent = [a for a in A if has(a, "form_submit")]
clean = [a for a in ok if not has(a, "form_error")]
users, happy = {a[0]["user"] for a in A}, {a[0]["user"] for a in ok}
print("[同一件事，四個成功率]")
for name, x, y in [("訂到的使用者 ÷ 打開過表單的使用者", len(happy), len(users)), ("訂到 ÷ 送出過", len(ok), len(sent)),
                   ("訂到 ÷ 打開表單", len(ok), len(A)), ("一次就訂到 ÷ 打開表單", len(clean), len(A))]:
    print(f"  {x / y:6.1%}  {name}（{x}/{y}）")
print("[時間]")
t = lambda g: median(int(a[-1]["t_seconds"]) for a in g)
bumpy = [a for a in ok if has(a, "form_error")]
lost = [a for a in sent if not has(a, "book_success")]
print(f"  一次訂到 {t(clean):.0f} 秒；出過錯才訂到 {t(bumpy):.0f} 秒；送出過但放棄 {t(lost):.0f} 秒後離開")
print("[出過幾次錯之後，最後有訂到的比例]")
for k in range(4):
    g = [a for a in sent if sum(x["event"] == "form_error" for x in a) == k]
    print(f"  {k} 次錯：{len(g):>5} 次嘗試，訂到 {sum(has(a, 'book_success') for a in g) / len(g):.0%}")
