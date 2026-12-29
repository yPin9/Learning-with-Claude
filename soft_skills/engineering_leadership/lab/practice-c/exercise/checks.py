"""面試官的檢查，不給候選人。每一條：（層次, 名稱, 函式）。層次是「回報」「沒人回報」「本來就對」。"""
from datetime import date, datetime


def fee(app, a, b):
    g = app.Gear(); g.lend("帳篷", "丁", a)
    return g.give_back("帳篷", b)[0]


def turn(app, *names):
    g = app.Gear(); g.lend("爐具", "丁", date(2026, 3, 2))
    for i, n in enumerate(names): g.queue("爐具", n, datetime(2026, 3, 3, 9 + i))
    return g.give_back("爐具", date(2026, 3, 4))[1]


CHECKS = [
    ("回報", "3 月 29 日到 4 月 5 日收 80 元", lambda app: fee(app, date(2026, 3, 29), date(2026, 4, 5)) == 80),
    ("回報", "整整一個月收 560 元", lambda app: fee(app, date(2026, 3, 1), date(2026, 4, 1)) == 560),
    ("本來就對", "剛好 3 天不收費", lambda app: fee(app, date(2026, 3, 2), date(2026, 3, 5)) == 0),
    ("沒人回報", "先登記的人先借到，和名字無關", lambda app: turn(app, "Zoe", "Amy") == "Zoe"),
]
