"""INC-25 當天對外說過什麼、沉默多久；以及承諾過的每個更新時刻，手上其實有什麼可以說。"""
import csv
from pathlib import Path

from ch02.text import pad
from ch02.timeline import load

CHAT = Path(__file__).resolve().parent.parent / "data" / "inc25" / "chat.csv"
START, STABLE = "12:01", "12:48"
# 人工從聊天室標出來的對外說法：時間 -> (對象, 那一則裡一定要有的字)。字對不上就停，不讓標記和原文脫節
OUT = {"12:21": ("主辦單位", "五分鐘"), "12:32": ("客服轉告客人", "每 15 分鐘")}
EVERY = 15


def m(t):
    return int(t[:2]) * 60 + int(t[3:])


def hm(x):
    return f"{x // 60:02d}:{x % 60:02d}"


def facts(t, data=None):
    """那一分鐘的 (放進來的有多少成功, 有多少人還在外面)。沒有資料回 None。"""
    r = (data or load()).get(t)
    if not r or not r["offered"]:
        return None
    tried = r["good"] + r["bad"]
    return (r["good"] / tried if tried else None), r["held"] / r["offered"]


def main():
    chat = {}
    for r in csv.DictReader(CHAT.open(encoding="utf-8")):
        chat.setdefault(r["time"], []).append(r["text"])
    for t, (_, word) in OUT.items():
        assert any(word in x for x in chat.get(t, [])), f"{t} 的聊天紀錄裡找不到「{word}」"
    data = load()
    print("[沉默的時間]")
    marks = [START, *OUT, STABLE]
    for a, b in zip(marks, marks[1:]):
        bad = sum(r["bad"] for t, r in data.items() if a <= t < b)
        who = OUT[b][0] if b in OUT else "放進來的都成功了，沒有對外說明的紀錄"
        print(f"  {a}～{b}　{m(b) - m(a):2d} 分鐘，{bad:6,.0f} 次送出失敗　→ {b} {who}")
    print(f"[12:32 說好每 {EVERY} 分鐘更新] 紀錄裡之後沒有任何一則；當時手上有的數字")
    t = m("12:32") + EVERY
    while t <= m("14:02"):
        f = facts(hm(t), data)
        text = "沒有資料" if f is None else f"放進來的 {f[0]:4.0%} 成功，{f[1]:3.0%} 的人在排隊頁"
        print(f"  {hm(t)}　{text}")
        t += EVERY


if __name__ == "__main__":
    main()
