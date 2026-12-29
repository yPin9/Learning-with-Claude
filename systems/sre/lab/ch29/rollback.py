"""回滾：時間花在哪裡、退回去真的會好嗎、凍結之後一次放出來會怎樣。"""
import json
import sqlite3

from ch02.text import pad
from srelab.data import rows

# 前後兩個數字來自事故紀錄（58 分發現、102 分止血）；中間 44 分怎麼分是本章的假設
INC24 = {"發現": 58, "查原因": 36, "決定": 2, "執行": 5, "生效": 1}


def clock():
    print("[INC-24 的 102 分鐘] 58 與 102 來自紀錄，後面四段怎麼分是假設")
    for k, v in INC24.items():
        print(f"  {pad(k, 8)}{v:3} 分  {'█' * max(1, round(v / 2))}")
    plans = {"當天": {}, "執行快五倍（5 → 1 分）": {"執行": 1}, "上版檢查，31 分抓到": {"發現": 31},
             "懷疑新版就先退，原因之後再查": {"查原因": 0}, "上面兩項一起": {"發現": 31, "查原因": 0},
             "再加自動退，不等人決定": {"發現": 31, "查原因": 0, "決定": 0, "執行": 1}}
    for name, change in plans.items():
        print(f"  {pad(name, 32)}{sum({**INC24, **change}.values()):4} 分")


class Old:
    """上一版：折扣欄位是一個整數，逾時的設定叫 pay_timeout（秒）。"""
    def write(self, db, i, cfg):
        assert cfg["pay_timeout"] > 0
        db.execute("INSERT INTO orders VALUES (?, ?)", (i, "100"))

    def read(self, text):
        return int(text)


class OldReadsBoth(Old):
    """先上一個只多學會「讀」新格式的舊版，寫的還是舊格式。"""
    def read(self, text):
        return json.loads(text)["amount"] if text.startswith("{") else int(text)


class New(OldReadsBoth):
    """新版：折扣要記是哪一張券。"""
    key = "pay_timeout"

    def write(self, db, i, cfg):
        assert cfg[self.key] > 0
        db.execute("INSERT INTO orders VALUES (?, ?)", (i, json.dumps({"code": "EARLY", "amount": 100})))


class NewRenamed(New):
    """同一次上版，順手把設定改名、單位改成毫秒。"""
    key = "pay_timeout_ms"


class NewCodeOnly(Old):
    """只改程式，資料和設定都不動。"""


def drill(old, new, after=None, undo_settings=True):
    """舊版 100 筆 → 新版 50 筆 → 退回舊版。回傳退回之後三件事各成功幾成。"""
    db, before = sqlite3.connect(":memory:"), {"pay_timeout": 30}
    db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, discount TEXT)")
    for i in range(100):
        old().write(db, i, before)
    for i in range(100, 150):
        new().write(db, i, after or before)
    cfg, back = before if undo_settings else (after or before), old()

    def ok(f, *a):
        try:
            f(*a)
            return True
        except (KeyError, ValueError):
            return False
    place = [ok(back.write, db, i, cfg) for i in range(150, 200)]
    look = [ok(back.read, t) for (t,) in db.execute("SELECT discount FROM orders WHERE id < 150 ORDER BY id")]
    db.close()
    return tuple(sum(x) / len(x) for x in (place, look[:100], look[100:]))


MS = {"pay_timeout_ms": 30_000}
DRILLS = {
    "只改程式": (Old, NewCodeOnly),
    "新版換了資料格式": (Old, New),
    "舊版先學會讀，新版才開始寫": (OldReadsBoth, New),
    "設定改名，只退程式": (OldReadsBoth, NewRenamed, MS, False),
    "設定改名，程式和設定一起退": (OldReadsBoth, NewRenamed, MS, True),
}


def rehearse():
    print("[回滾演練] 舊版 100 筆 → 新版 50 筆 → 退回舊版，然後：")
    print("  " + pad("", 30) + pad("下新訂單", 10, True) + pad("查更早的訂單", 14, True) + pad("查新版那 50 筆", 16, True) + "  結論")
    for name, args in DRILLS.items():
        r = drill(*args)
        print("  " + pad(name, 30) + "".join(pad(f"{x:.0%}", w, True) for x, w in zip(r, (10, 14, 16))) + ("  可以退" if min(r) == 1 else "  會出新問題"))


def batch():
    all_ = rows("changes")
    code = [r for r in all_ if r["kind"] == "code"]
    hit = [r for r in all_ if r["incident"]]
    p = len(hit) / len(all_)
    print(f"[堆起來一次放] 十二週 {len(all_)} 筆變更，{len(hit)} 筆標了事故編號，平均 {p:.1%}")
    for n in (1, 10, 45, 113):
        print(f"  一次放 {n:3} 筆：至少一筆會出事的機會 {1 - (1 - p) ** n:4.0%}；出事時的嫌疑犯 {n} 個")
    can = [r for r in code if r["canary"] == "yes"]
    bad = sum(bool(r["incident"]) for r in code)
    luck = 1.0
    for i in range(bad):
        luck *= (len(code) - len(can) - i) / (len(code) - i)
    print(f"[小量放行有用嗎] 程式變更 {len(code)} 筆，有小量放行 {len(can)} 筆；出事的 {bad} 筆全部沒有。就算完全沒用，碰巧這樣的機會也有 {luck:.0%}")


if __name__ == "__main__":
    clock()
    rehearse()
    batch()
