"""把範例雷達一次改一處：該紅的要紅，合理的不同判定要照樣通過。"""
import copy
import sys
from datetime import date

sys.path.insert(0, ".")
from ch36.radar import check, rows

T = date(2027, 1, 4); BASE = rows("ch36/radar.csv"); EX = rows("ch36/exceptions.csv")


def edit(name, **kw):
    r = copy.deepcopy(BASE); next(x for x in r if x["name"] == name).update(kw); return r


def new(ring): return BASE + [dict(name="Rust", ring=ring, scope="解析匯入檔", why="解析一筆要花多久還沒有量過", owner="柏翰", next_check="2027-02-05", until="2027-03-31", done="同一份檔案整條匯入快一成以上", second="")]


RED = [
    ("漏掉一項在用的", BASE[1:], T, EX), ("同一項放兩個環", BASE + [BASE[0]], T, EX), ("環的名字打錯", edit("Go", ring="保留"), T, EX),
    ("沒有範圍", edit("cron", scope=""), T, EX), ("理由是大家都在用", edit("Vue", why="這是目前業界的主流選擇之一"), T, EX),
    ("兩項理由一樣", edit("Vue", why=BASE[0]["why"]), T, EX), ("負責人寫平台組", edit("Redis", owner="平台組"), T, EX),
    ("下次檢查排到三年後", edit("Python", next_check="2030-01-04"), T, EX), ("退場沒有最後一天", edit("Elasticsearch", until=""), T, EX),
    ("退場沒寫怎樣算退完", edit("Elasticsearch", done="停用"), T, EX), ("停止維護的放採用", edit("jQuery 外掛", ring="採用", second="若薇 2027-04-05"), T, EX),
    ("只有一人會，沒有第二個人", edit("Go", second=""), T, EX), ("第二個人就是第一個人", edit("Go", second="思妤 2027-04-05"), T, EX),
    ("在正式環境的放評估", edit("Terraform", ring="評估"), T, EX), ("沒用過的直接採用", new("採用"), T, EX),
    ("過了三月，沒有人更新", BASE, date(2027, 3, 1), EX), ("例外過期", BASE, T, [EX[0] | {"until": "2026-12-31"}]),
    ("例外沒有期限", BASE, T, [EX[0] | {"until": ""}]),
]
GREEN = [
    ("Go 改成退場，明年併回單體", edit("Go", ring="退場", until="2028-01-28", done="auth 併回單體，正式環境沒有 Go 程式"), T, EX),
    ("Terraform 直接退場", edit("Terraform", ring="退場", done="auth 的主機改用另一種方式建立"), T, EX),
    ("cron 也退場", edit("cron", ring="退場", until="2027-12-17", done="所有排程都移到同一個地方執行"), T, EX),
    ("Vue 退場，只留 React", edit("Vue", ring="退場", next_check="2027-06-25", until="2028-12-29", done="店家後台全部頁面改用 React"), T, EX),
    ("想評估 Rust", new("評估"), T, EX), ("沒有任何例外", BASE, T, []),
]
wrong = 0
for title, cases, want in (("該變紅", RED, True), ("合理的不同判定", GREEN, False)):
    print(title)
    for name, radar, today, ex in cases:
        bad = check(radar, today, exceptions=ex).bad; ok = bool(bad) == want; wrong += not ok
        print(f"  {'✓' if ok else '判錯'} {name}" + (f" → {bad[0]}" if bad else ""))
empty = check([], T).finish(); wrong += empty != 2
print(f"判錯 {wrong} 種"); sys.exit(bool(wrong))
