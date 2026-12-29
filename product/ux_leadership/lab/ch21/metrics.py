"""把事件整理成一次嘗試一列，並提供「叫得出名字、算得出現況」的指標。資料是合成的。"""
import csv
from collections import defaultdict


def attempts():
    att = defaultdict(list)
    for r in csv.DictReader(open("data/events.csv", encoding="utf-8")):
        att[r["attempt"]].append(r)
    out = []
    for a in att.values():
        ev = [x["event"] for x in a]
        out.append({"user": a[0]["user"], "device": a[0]["device"], "tenure": a[0]["tenure"], "date": a[0]["date"],
                    "sent": "form_submit" in ev, "ok": "book_success" in ev, "err": "form_error" in ev,
                    "first": next((x["detail"] for x in a if x["event"] == "form_error"), "")})
    return out


def _test(task):
    rows = [r for r in csv.DictReader(open("data/usability_sessions.csv", encoding="utf-8")) if r["version"] == "v1" and r["task"] == task]
    return sum(int(r["success"]) for r in rows), len(rows)


A = attempts()
rate = lambda key, g=None: (sum(key(a) for a in (g or A)), len(g or A))
METRICS = {  # 名稱 → (分子, 分母)
    "訂房完成率": lambda: rate(lambda a: a["ok"]),
    "無錯完成率": lambda: rate(lambda a: a["ok"] and not a["err"]),
    "手機訂房完成率": lambda: rate(lambda a: a["ok"], [a for a in A if a["device"] == "mobile"]),
    "T2 完成人數": lambda: _test("T2"),
    "T3 完成人數": lambda: _test("T3"),
    "每人每週打開表單次數": lambda: (len(A) / 4, len({a["user"] for a in A})),
}
