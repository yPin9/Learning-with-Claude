"""建立包裹：伺服器做完了、回應卻沒回到店家手上，店家重送。四種做法各多出幾件。"""
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.faults import Crash, Faults, until_done
from sdlab.stats import table

ORDERS, KEEP_H, LATE_H = 2_000, 24, 62          # 鍵留 24 小時；週五 18:00 失敗，週一 08:00 才重送＝62 小時


def run(how, late):
    con = sqlite3.connect(":memory:"); f = Faults(case.SEED, before=.02, between=.01, reply=.02)
    con.executescript("CREATE TABLE p(id INTEGER PRIMARY KEY, order_no TEXT); CREATE TABLE k(key TEXT PRIMARY KEY, at REAL);")
    if how == "店家訂單編號不可重複": con.execute("CREATE UNIQUE INDEX one ON p(order_no)")
    for n in range(ORDERS):
        order, tries = f"A{n:05d}", [0]
        def step():
            now = tries[0] * LATE_H if late else 0; tries[0] += 1
            f.at("before")
            if "鍵" in how:
                con.execute("DELETE FROM k WHERE at < ?", (now - KEEP_H,)); con.commit()
                if con.execute("SELECT 1 FROM k WHERE key=?", (order,)).fetchone(): f.at("reply"); return
            try:
                con.execute("INSERT INTO p(order_no) VALUES(?)", (order,))
                if how == "鍵，另外存": con.commit(); f.at("between")
                if "鍵" in how: con.execute("INSERT INTO k VALUES(?,?)", (order, now))
                con.commit()
            except sqlite3.IntegrityError: con.rollback()             # 已經有了：回傳原本那一件
            f.at("reply")
        until_done(step)
    return con.execute("SELECT count(*) - count(DISTINCT order_no) FROM p").fetchone()[0], dict(f.hits)


def main():
    rows = [(how, *(run(how, late)[0] for late in (False, True))) for how in ("什麼都不做", "鍵，另外存", "鍵，和包裹同一筆交易", "店家訂單編號不可重複")]
    print(f"[{ORDERS:,} 張訂單，2% 的回應在路上掉了] 多出來的包裹")
    table(rows, ["做法", "馬上重送", f"{LATE_H} 小時後才重送"], right=(1, 2))


if __name__ == "__main__": main()
