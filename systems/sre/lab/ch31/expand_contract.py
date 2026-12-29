"""付款狀態從一個是非欄位（paid）搬到新欄位（pay_state）。
第一張表：每一版程式碰到每一種結構會怎樣。第二張表：這一版跑過一陣子之後，退回舊版會怎樣。"""
import sqlite3
import sys

from ch02.text import pad

OLD_PAID, OLD_OPEN, NEW, HELD = 60, 40, 10, 5
PROGRAMS = {"1": "只認識舊欄位", "2": "兩欄都寫，讀舊的", "3": "兩欄都寫，讀新的", "4": "只認識新欄位"}
SHAPES = {"原樣": [], "加了新欄位": ["add"], "回填完": ["add", "fill"], "刪了舊欄位": ["add", "fill", "drop"], "一步改名": ["rename"]}
DDL = {
    "add": "ALTER TABLE orders ADD COLUMN pay_state TEXT",
    "fill": "UPDATE orders SET pay_state = CASE paid WHEN 1 THEN 'paid' ELSE 'unpaid' END WHERE pay_state IS NULL",
    "drop": "ALTER TABLE orders DROP COLUMN paid",
    "rename": "ALTER TABLE orders RENAME COLUMN paid TO pay_state",
}


def fresh(shape):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, paid INTEGER DEFAULT 0)")
    db.executemany("INSERT INTO orders(paid) VALUES (?)", [(1,)] * OLD_PAID + [(0,)] * OLD_OPEN)
    for step in SHAPES[shape]:
        db.execute(DDL[step])
    return db


def write(db, v, state, n):
    """這一版程式收到 n 筆狀態是 state 的訂單，會怎麼存。舊欄位只裝得下「付了」和「沒付」。"""
    old = int(state == "paid")
    sql = {"1": ("INSERT INTO orders(paid) VALUES (?)", (old,)), "4": ("INSERT INTO orders(pay_state) VALUES (?)", (state,))}
    q, args = sql.get(v, ("INSERT INTO orders(paid, pay_state) VALUES (?, ?)", (old, state)))
    db.executemany(q, [args] * n)


def count(db, v, state):
    if v in "12":
        return db.execute("SELECT count(*) FROM orders WHERE paid = ?", (int(state == "paid"),)).fetchone()[0]
    return db.execute("SELECT count(*) FROM orders WHERE pay_state = ?", (state,)).fetchone()[0]


def cell(v, shape):
    db = fresh(shape)
    try:
        write(db, v, "paid", NEW)
        gap = OLD_PAID + NEW - count(db, v, "paid")
    except sqlite3.OperationalError:
        return "報錯"
    return f"少看到 {gap} 筆" if gap else "正常"


def back(frm, to, held=False):
    """frm 在「回填完」的結構上跑過一陣子，然後退到 to。回傳 to 看錯幾筆。"""
    db = fresh("回填完")
    write(db, frm, "paid", NEW)
    if held:
        write(db, frm, "held", HELD)
    if held and to in "12":
        # 舊程式每分鐘取消「沒付款」的訂單並放掉座位；先保留座位的那幾筆，在它眼裡就是沒付款
        return f"放掉 {db.execute('SELECT count(*) FROM orders WHERE paid = 0 AND pay_state = ?', ('held',)).fetchone()[0]} 筆保留的座位"
    gap = OLD_PAID + NEW - count(db, to, "paid")
    return f"{gap} 筆付了錢變沒付" if gap else "可以"


def again(refill):
    """退到第 1 版收了 NEW 筆，再直接上第 3 版。第 1 版不會寫新欄位。"""
    db = fresh("回填完")
    write(db, "1", "paid", NEW)
    if refill:
        db.execute(DDL["fill"])
    gap = OLD_PAID + NEW - count(db, "3", "paid")
    return f"少看到 {gap} 筆" if gap else "正常"


if __name__ == "__main__":
    print("[每一版程式碰到每一種結構] 原有 60 筆已付款，這一版再收 10 筆")
    print("  " + (pad("程式", 24) + "".join(pad(s, 16) for s in SHAPES)).rstrip())
    grid = {(v, s): cell(v, s) for v in PROGRAMS for s in SHAPES}
    for v, name in PROGRAMS.items():
        print("  " + pad(f"{v} {name}", 24) + "".join(pad(grid[v, s], 16) for s in SHAPES).rstrip())
    path = [("1", "原樣"), ("1", "加了新欄位"), ("2", "加了新欄位"), ("2", "回填完"), ("3", "回填完"), ("4", "回填完"), ("4", "刪了舊欄位")]
    print("[走得通的順序] " + " → ".join(f"{v}／{s}" for v, s in path))
    if any(grid[p] != "正常" for p in path):
        sys.exit("這條路有一站不正常：" + str([p for p in path if grid[p] != "正常"]))

    print("[跑過一陣子再退版] 結構都是「回填完」；欄是退到哪一版")
    print("  " + pad("本來跑的", 38) + "".join(pad(f"退到 {v}", 24) for v in "321").rstrip())
    for label, frm, held in (("2 兩欄都寫，讀舊的", "2", False), ("3 兩欄都寫，讀新的", "3", False),
                             ("3 同上，開關打開：有「先保留」的訂單", "3", True), ("4 只認識新欄位", "4", False)):
        row = [("—" if int(to) >= int(frm) else back(frm, to, held)) for to in "321"]
        print("  " + pad(label, 38) + "".join(pad(x, 24) for x in row).rstrip())
    print(f"[退到第 1 版之後，再重新上第 3 版] 直接上：{again(False)}；先重跑一次回填：{again(True)}")
