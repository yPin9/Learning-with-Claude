"""11 個問題 × 4 種現有資料：哪些回答得了，哪些只給線索，哪些完全沒有。
●／◐ 是作者的判斷，但每一格都要當場從資料算出或引出證據，拿不出來就直接失敗。"""
import csv
import re
from collections import defaultdict
from pathlib import Path

read = lambda n: list(csv.DictReader(open(f"data/{n}.csv", encoding="utf-8")))
att = defaultdict(list)
for r in read("events"):
    att[r["attempt"]].append(r)
A = list(att.values())
has = lambda a, e: any(x["event"] == e for x in a)
rate = lambda g: sum(has(a, "book_success") for a in g) / len(g)
tickets, ses = read("support_tickets"), [r for r in read("usability_sessions") if r["version"] == "v1"]
talk = {}
for p in Path("data/interviews").glob("I*.md"):
    for k, t in re.findall(r"^- (A\d+)：(.+)$", p.read_text(encoding="utf-8"), re.M):
        talk[f"{p.stem}-{k}"] = t


def say(*refs):  # say(("I02-A3", "群組")) → 出處；引的字不在原話裡就失敗
    for ref, word in refs:
        assert word in talk[ref], f"{ref} 沒有「{word}」"
    return "、".join(ref for ref, _ in refs)


def ux(i):
    n = sum(t["ux_id"] == i for t in tickets)
    assert n, i
    return f"{i} 有 {n} 張"


def task(t):
    g = [r for r in ses if r["task"] == t]
    return f"{t} 完成 {sum(int(r['success']) for r in g)}/{len(g)}"


opened, sent = len(A), sum(has(a, "form_submit") for a in A)
ok = sum(has(a, "book_success") for a in A)
mob, desk = ([a for a in A if a[0]["device"] == d] for d in ("mobile", "desktop"))
e4012 = sum(x["detail"] == "E-4012" for a in A for x in a)

# 問題: {來源: (●或◐, 證據)}；沒寫的來源＝回答不了
Q = {
    "多少次嘗試沒有訂到": {"events": ("●", f"{opened - ok}/{opened}")},
    "在哪一步離開最多": {"events": ("●", f"送出前 {opened - sent}，送出後 {sent - ok}"), "tickets": ("◐", ux("UX-01"))},
    "手機比桌機差多少": {"events": ("●", f"{rate(mob):.1%} 對 {rate(desk):.1%}"), "interviews": ("◐", say(("I02-A2", "手機")))},
    "E-4012 是哪一欄造成的": {"events": ("◐", f"只有代碼，{e4012} 次"), "tickets": ("◐", ux("UX-05")), "interviews": ("◐", say(("I01-A4", "斜線")))},
    "一般人做不做得到": {"sessions": ("●", f"{task('T2')}、{task('T3')}"), "interviews": ("◐", say(("I04-A3", "同事")))},
    "訂不到時怎麼繞過去": {"interviews": ("●", say(("I01-A5", "門口"), ("I02-A3", "群組"), ("I06-A2", "同事")))},
    "誰在替誰訂、為什麼": {"interviews": ("●", say(("I02-A4", "大部分"), ("I03-A1", "怡君"), ("I06-A1", "Tab")))},
    "為什麼沒送出就離開": {},
    "表單縮短，完成率會升多少": {},
    "行事曆同步有沒有人需要": {},
    "流失的租戶為什麼離開": {"interviews": ("◐", say(("I05-A4", "價格")))},
}
SRC = {"events": "行為事件", "sessions": "易用性測試", "tickets": "客服單", "interviews": "訪談"}
wide = lambda s, n: s + " " * (n - sum(2 if ord(c) > 0x2000 else 1 for c in s))
print("事件 測試 客服 訪談  問題")
for q, cells in Q.items():
    print("  ".join(f" {cells[s][0] if s in cells else '·'} " for s in SRC) + "  " + q)
    for s, (_, ev) in cells.items():
        print(" " * 24 + f"{SRC[s]}：{ev}")
print()
for s, name in SRC.items():
    print(f"{wide(name, 12)}直接回答 {sum(c.get(s, '·')[0] == '●' for c in Q.values())} 題，只給線索 {sum(c.get(s, '·')[0] == '◐' for c in Q.values())} 題")
full = [q for q, c in Q.items() if any(v[0] == "●" for v in c.values())]
hint = [q for q, c in Q.items() if c and q not in full]
print(f"合計 {len(Q)} 題：{len(full)} 題有直接的答案，{len(hint)} 題只有線索，{len(Q) - len(full) - len(hint)} 題完全沒有資料")
