"""同時在跑的程式版本 × 資料庫的樣子：誰會壞，壞得大不大聲。用 SQLite 真的跑一次，不是查表。
滾動部署時，建單、寫事件、讀歷程可能由不同版本的程式處理，所以把每一種分工都跑過，取最糟的結果。"""
import itertools
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab.stats import table

FEB, MAR = "2027-02-01", "2027-03-01"
SHAPES = {"0 原樣": "", "1 加欄位，有預設值": f", parcel_month TEXT NOT NULL DEFAULT '{FEB}'", "2 拿掉預設值": ", parcel_month TEXT NOT NULL"}


class Old:
    """不知道有月份這回事。"""
    def parcel(self, db): db.execute("INSERT INTO parcels(id) VALUES(1)")
    def event(self, db, n): db.execute("INSERT INTO events(parcel_id, n) VALUES(1, ?)", (n,))
    def read(self, db): return len(db.execute("SELECT n FROM events WHERE parcel_id = 1").fetchall())


class Bridge(Old):
    """寫事件時抄包裹的月份；建單還是用預設值，讀也還不帶月份。"""
    def event(self, db, n): db.execute("INSERT INTO events(parcel_id, n, parcel_month) SELECT id, ?, parcel_month FROM parcels WHERE id = 1", (n,))


class New(Bridge):
    """三月起建單給真的月份；讀的時候帶月份，資料庫才跳得過其他份。"""
    def parcel(self, db): db.execute("INSERT INTO parcels(id, parcel_month) VALUES(1, ?)", (MAR,))
    def read(self, db): return len(db.execute("SELECT n FROM events WHERE parcel_id = 1 AND parcel_month = (SELECT parcel_month FROM parcels WHERE id = 1)").fetchall())


CODE = {"舊": Old(), "過渡": Bridge(), "新": New()}
GROUPS = [("舊",), ("舊", "過渡"), ("過渡", "新"), ("舊", "新"), ("新",)]


def one(column, maker, writers, reader):
    """建一件、寫八筆、讀一次。寫事件的可能是兩版輪流。回傳 正常／報錯／少幾筆。"""
    db = sqlite3.connect(":memory:")
    db.executescript(f"CREATE TABLE parcels(id INTEGER PRIMARY KEY{column}); CREATE TABLE events(parcel_id INTEGER NOT NULL, n INTEGER NOT NULL{column});")
    try:
        maker.parcel(db)
        for n in range(8): writers[n % len(writers)].event(db, n)
        got = reader.read(db)
    except sqlite3.Error as e: return 1, "報錯：沒有這一欄" if " column" in str(e) else "報錯：這一欄必填"
    return (0, "正常") if got == 8 else (2, f"安靜地少 {8 - got} 筆")


def worst(group, column):
    vs = [CODE[g] for g in group]; writers = [(v,) for v in vs] + ([tuple(vs)] if len(vs) > 1 else [])
    return max(one(column, m, w, r) for m, w, r in itertools.product(vs, writers, vs))


def main():
    rows = [(" ＋ ".join(g), *(worst(g, c)[1] for c in SHAPES.values())) for g in GROUPS]
    print("[同時在跑的版本 × 資料庫的樣子] 每一格跑遍所有分工，取最糟的"); table(rows, ["同時在跑", *SHAPES])
    got = {(g, s): worst(g, c)[0] for g in GROUPS for s, c in SHAPES.items()}
    s0, s1, s2 = SHAPES
    path = [(("舊",), s0), (("舊",), s1), (("舊", "過渡"), s1), (("過渡", "新"), s1), (("新",), s1), (("新",), s2)]
    assert all(got[p] == 0 for p in path) and got[("舊", "新"), s1] == 2 and got[("舊",), s2] == 1
    print(f"[走得通的路] {' → '.join(f'{'＋'.join(g)}／{s[0]}' for g, s in path)}：{len(path)} 站都正常")


if __name__ == "__main__": main()
