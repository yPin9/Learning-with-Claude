"""替 parcels 補「結案時間」：分批、可續跑，同時有新程式在寫。進度記在不同地方，當機後結果不同。"""
import sys

sys.path.insert(0, ".")
from sdlab import db, faults
from sdlab.stats import table

NOW, BATCH = "2026-12-28 00:00:00", 500
CLOSE = "(SELECT min(occurred_at) FROM events e WHERE e.parcel_id = parcels.id AND e.status = 'delivered')"


def start():
    """20,000 件的縮小版；NOW 之後的事件還沒發生。新欄位是空的，表示還沒結案或還沒補。"""
    con = db.build(); con.isolation_level = None
    con.execute("DELETE FROM events WHERE occurred_at > ?", (NOW,))
    con.execute("ALTER TABLE parcels ADD COLUMN closed_at TEXT"); con.execute("CREATE TABLE progress(done_to INTEGER)"); con.execute("INSERT INTO progress VALUES(0)")
    return con


def missing(con): return con.execute(f"SELECT count(*) FROM parcels WHERE closed_at IS NOT {CLOSE}").fetchone()[0]


def fill(con, a, b): return con.execute(f"UPDATE parcels SET closed_at = {CLOSE} WHERE id > ? AND id <= ? AND closed_at IS NULL AND {CLOSE} IS NOT NULL", (a, b)).rowcount


def job(con, mark, f, log):
    """從進度表記的地方接著做。mark：進度和資料同一筆交易、先記進度、後記進度。"""
    top = con.execute("SELECT max(id) FROM parcels").fetchone()[0]
    while (a := con.execute("SELECT done_to FROM progress").fetchone()[0]) < top:
        b = a + BATCH; save = lambda: con.execute("UPDATE progress SET done_to = ?", (b,))
        if mark == "先記": save(); f.at("空隙")
        con.execute("BEGIN")
        try:
            log["批"] += 1; log["改"] += fill(con, a, b)
            if mark == "同一筆": save()
            f.at("交易中"); con.execute("COMMIT")
        except faults.Crash: con.execute("ROLLBACK"); raise
        if mark == "後記": f.at("空隙"); save()


def main():
    base = start(); need = missing(base); total = base.execute("SELECT count(*) FROM parcels").fetchone()[0]
    print(f"[補結案時間] {total:,} 件，其中 {need:,} 件已結案、欄位是空的；一批 {BATCH} 件，交易中、交易與進度之間各有一成機率當掉")
    rows, seen = [], {}
    for mark, name in (("同一筆", "進度和資料同一筆交易"), ("後記", "做完再記進度"), ("先記", "先記進度再做")):
        con = start(); log = {"批": 0, "改": 0}; f = faults.Faults(seed=7, 交易中=.1, 空隙=.1)
        runs = faults.until_done(lambda: job(con, mark, f, log)); left = missing(con); seen[mark] = left
        done = con.execute("SELECT done_to FROM progress").fetchone()[0]
        rows.append((name, runs, log["批"], f"{done:,}", f"{left:,}"))
    table(rows, ["進度怎麼記", "啟動幾次", "跑了幾批", "進度表說做到", "實際還缺"], right=(1, 2, 3, 4))
    assert seen["同一筆"] == seen["後記"] == 0 < seen["先記"]
    print("[補完之後再查一次] 條件：已簽收卻沒有結案時間。前兩種 0 件，第三種靠這一查才會發現")


if __name__ == "__main__": main()
