"""多溫層：站在 2026-03-19，用派車隊過去每週做完的計畫工作件數，重抽五千次未來。"""
import sys
from datetime import date, datetime, timedelta

from record import pct, rows
from ellab.sim import finish_days

ASK = datetime(2026, 3, 16)  # 3/19 那一週的星期一；只用這天以前的資料
ITEMS = 48                   # 假設：排在前面的加上多溫層自己，共 48 件計畫工作
items = [x for x in rows("work_items") if x["team"] == "派車隊" and x["type"] != "插單" and x["finished"]]


def weekly(start, end):
    n = (end - start).days // 7
    return [sum(start + timedelta(days=7 * i) <= x["finished"] < start + timedelta(days=7 * (i + 1)) for x in items) for i in range(n)]


def show(name, past, todo=ITEMS):
    w = finish_days(past, todo)
    d = lambda q: (ASK + timedelta(days=7 * pct(w, q))).strftime("%m/%d")
    by = lambda day: (w <= (day - ASK.date()).days / 7).mean()
    print(f"  {name:　<14}每週 {sum(past) / len(past):.1f} 件｜五成 {d(50)}｜八成 {d(80)}｜九成 {d(90)}｜6/30 前 {by(date(2026, 6, 30)):.0%}｜8/29 前 {by(date(2026, 8, 29)):.0%}")


if __name__ == "__main__":
    new, old = weekly(datetime(2026, 2, 2), ASK), weekly(datetime(2025, 12, 22), datetime(2026, 2, 2))
    print("每週做完的計畫工作　12/22～2/1：", old, "　2/2～3/15：", new)
    show("只用 2/2 之後", new)
    show("只用 2/2 之前", old)
    show("十二週全部", old + new)
    show("2/2 之後，範圍多兩成", new, round(ITEMS * 1.2))
    for todo in (ITEMS, round(ITEMS * 1.2)):
        left, day = todo, ASK
        while left > 0:
            left -= weekly(day, day + timedelta(days=7))[0]; day += timedelta(days=7)
        early = (finish_days(new, todo) <= (day - ASK).days // 7).mean()
        print(f"[後來] 3/16 起做完 {todo} 件計畫工作的那一週，結束在 {day:%m/%d}（只用 2/2 之後去模擬，這麼早做完的機會 {early:.1%}）")
