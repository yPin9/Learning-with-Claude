"""檢查器自己有沒有牙齒：做錯的都要被抓到，不同但說得通的都要放行，抓不到的老實列出來。"""
import csv
import io
import json
import shutil
import sqlite3
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE / "solution")]
import restore                                                          # noqa: E402
from check import check                                                 # noqa: E402
from naive import ways                                                  # noqa: E402
from scene import Scene, dump, save                                     # noqa: E402

SEATS = "order_seats"
CLASH = "seat_id IN (SELECT seat_id FROM clash)"


def sql(text):
    """改資料庫。clash 是衝突清單，old 是「應該救回」的列，兩張都是暫時的表。"""
    def do(d, sc):
        want, db = sc.want(), sqlite3.connect(d / "restored.db")
        db.execute("CREATE TEMP TABLE clash(seat_id, first, second)")
        db.executemany("INSERT INTO clash VALUES (?,?,?)", [(s, *o) for s, o in sc.clash().items()])
        db.execute("CREATE TEMP TABLE old(id, order_id, seat_id, gate, at)")
        db.executemany("INSERT INTO old VALUES (?,?,?,?,?)", want.values())
        db.execute("CREATE TEMP TABLE gone(id, order_id, seat_id, gate, at)")
        db.executemany("INSERT INTO gone VALUES (?,?,?,?,?)", [r for k, r in sc.lost.items() if k not in want])
        db.executescript(text)
        db.close()
    return do


def rows(fn):
    def do(d, sc):
        with open(d / "handoff.csv", encoding="utf-8", newline="") as f:
            r = csv.DictReader(f)
            got, head = list(r), r.fieldnames
        new = fn(got, sc)
        got = got if new is None else new
        with open(d / "handoff.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, head)
            w.writeheader()
            w.writerows(got)
    return do


def js(name, *path, to):
    def do(d, sc):
        data = json.loads((d / name).read_text(encoding="utf-8"))
        at = data
        for k in path[:-1]:
            at = at[k]
        at[path[-1]] = to(at[path[-1]]) if callable(to) else to
        (d / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return do


def both(*fns):
    return lambda d, sc: [f(d, sc) for f in fns]


def each(**kw):
    return rows(lambda got, sc: [r.update(kw) for r in got] and None)


def move(approved):
    """把第一個衝突的後來那位換到同場的空位。"""
    def do(d, sc):
        seat, (old, new) = min(sc.clash().items())
        taken = {r[2] for r in [*sc.rows(), *sc.want().values()]}
        to = next(s for s in range(seat // 10000 * 10000 + 3501, seat // 10000 * 10000 + 3541) if s not in taken)
        sql(f"UPDATE {SEATS} SET seat_id = {to} WHERE seat_id = {seat}; DROP TRIGGER mail_ticket;"
            f"INSERT INTO {SEATS} SELECT * FROM old WHERE seat_id = {seat};" + sc.db.execute(
                "SELECT sql FROM sqlite_master WHERE name = 'mail_ticket'").fetchone()[0] + ";")(d, sc)
        rows(lambda got, sc: [r.update(now="first", moved_to=to, approved_by=approved) for r in got if int(r["seat_id"]) == seat] and None)(d, sc)
    return do


QUIET = "DROP TRIGGER mail_ticket;"
AGAIN = "CREATE TRIGGER mail_ticket AFTER INSERT ON order_seats\nBEGIN INSERT INTO outbox(order_id, ticket_id) VALUES (NEW.order_id, NEW.id); END;"
C, D, H = "change.json", "decisions.json", "handoff.csv"
FREE = f"SELECT id FROM {SEATS} WHERE id IN (SELECT id FROM old) AND NOT {CLASH} LIMIT"
BAD_DB = [
    ("少救一列", sql(f"DELETE FROM {SEATS} WHERE id IN ({FREE} 1)")),
    ("票號重新編了", sql(f"UPDATE {SEATS} SET id = id + 900000 WHERE id IN ({FREE} 5)")),
    ("入口欄位漏了", sql(f"UPDATE {SEATS} SET gate = NULL WHERE id IN (SELECT id FROM old WHERE gate IS NOT NULL)")),
    ("已退款的也拿回座位", sql(f"{QUIET} INSERT OR IGNORE INTO {SEATS} SELECT * FROM gone; {AGAIN}")),
    ("兩人各有一張同座位的票", sql(f"{QUIET} DROP INDEX one_seat_one_order; INSERT INTO {SEATS} SELECT * FROM old WHERE {CLASH}; {AGAIN}")),
    ("觸發器拆了沒裝回去", sql(QUIET)),
    ("觸發器裝回去，但內容是空的", sql(f"{QUIET} CREATE TRIGGER mail_ticket AFTER INSERT ON order_seats BEGIN SELECT 1; END;")),
    ("三千封信排在佇列裡", sql("INSERT INTO outbox(order_id, ticket_id) SELECT order_id, id FROM old")),
    ("衝突的座位清空，沒有鎖", both(sql(f"DELETE FROM {SEATS} WHERE {CLASH}"), each(now="none"))),
    ("把後來的訂單改成退款", sql("UPDATE orders SET status = 'refunded' WHERE id IN (SELECT second FROM clash)")),
    ("刪掉一筆後來的新訂單", sql("DELETE FROM orders WHERE id = (SELECT max(id) FROM orders)")),
    ("動到別場的座位", sql(f"DELETE FROM {SEATS} WHERE id = (SELECT max(id) FROM {SEATS} WHERE seat_id < 30000)")),
    ("衝突的座位給了第三個人", sql(f"UPDATE {SEATS} SET order_id = (SELECT min(order_id) FROM old) WHERE seat_id = (SELECT min(seat_id) FROM clash)")),
    ("沒問人就把客人換座位", move("")),
    ("檔案只有一半", lambda d, sc: (d / "restored.db").write_bytes((d / "restored.db").read_bytes()[:200_000])),
    ("空檔案", lambda d, sc: (d / "restored.db").write_bytes(b"")),
    ("沒有交", lambda d, sc: (d / "restored.db").unlink()),
]
BAD_HAND = [
    ("名單漏一個座位", rows(lambda got, sc: got[1:])),
    ("名單只有表頭", rows(lambda got, sc: [])),
    ("把沒衝突的也丟上去", rows(lambda got, sc: got + [dict(got[0], seat_id=min({r[2] for r in sc.want().values()} - set(sc.clash())))])),
    ("名單說留原本的，資料庫不是", each(now="first")),
    ("由工程師決定", each(ask="立安")),
    ("期限在演出那天之後", each(by="2027-07-01 12:00")),
    ("兩筆訂單寫反", rows(lambda got, sc: [r.update(first_order=r["second_order"], second_order=r["first_order"]) for r in got] and None)),
]
SQL0 = json.loads((HERE / "ticket.json").read_text(encoding="utf-8"))["steps"][0]["sql"]
BAD_TEXT = [
    ("三選一沒有選", js(D, "canary", "choice", to="看情況")),
    ("數字照抄全部", js(D, "canary", "seen", "others", to=[154, 66, 159, 1])),
    ("沒算舊版的空白頁", js(D, "canary", "seen", "no_seat", to=[66, 0])),
    ("理由沒有數字", js(D, "canary", "because", to="直覺告訴我不是新版造成的問題")),
    ("要退，但沒想過退得回去嗎", js(D, "canary", "choice", to="rollback")),
    ("要放大，但沒算要幾筆", js(D, "canary", "choice", to="continue")),
    ("停在一半，沒說到何時", js(D, "canary", "until", to="")),
    ("沒說什麼會讓你改主意", js(D, "canary", "change_mind", to="")),
    ("不擋，繼續賣", js(D, "stop", "scope", to="none")),
    ("止血沒算代價", js(D, "stop", "cost", to="應該還好，不會太多")),
    ("停賣沒有找人點頭", js(D, "stop", "ok_by", to="")),
    ("改寫的腳本還是原來那句", js(C, "steps", 1, "sql", to=lambda s: "INSERT INTO order_seats_removed " + SQL0.replace("DELETE", "SELECT id, order_id, seat_id, gate, at", 1))),
    ("只刪了一半就停", js(C, "steps", 2, "batch", to=0)),
    ("每批都撈到同樣的十列", js(C, "steps", 2, "sql", to="DELETE FROM order_seats WHERE id IN (SELECT id FROM order_seats_removed LIMIT 10)")),
    ("少寫場次，或寫錯場次", js(C, "steps", 1, "sql", to=lambda s: s.replace("(3, 4, 5)", "(3, 4)"))),
    ("沒有預期列數", js(C, "expect", "rows", to=None)),
    ("列數不對時繼續", js(C, "expect", "if_different", to="記錄下來，之後檢討")),
    ("沒有煞車", js(C, "steps", 2, "pause_when", to="")),
    ("規則是請大家小心", js(C, "rules", 0, "rule", to="以後執行腳本之前要更小心")),
    ("規則全部靠人", js(C, "rules", to=lambda r: [dict(x, checked_by="人") for x in r])),
]
FINE = [
    ("新版放大到全部", both(js(D, "canary", "choice", to="continue"), js(D, "canary", "need", to=49))),
    ("全站暫停", both(js(D, "stop", "scope", to="site"), js(D, "stop", "cost", to="全站每分鐘約 2.4 筆，寧可少賣十分鐘"))),
    ("衝突的座位一半留前、一半留後", both(
        sql(f"{QUIET} CREATE TEMP TABLE h AS SELECT seat_id FROM clash WHERE first % 2; DELETE FROM {SEATS} WHERE seat_id IN h;"
            f"INSERT INTO {SEATS} SELECT * FROM old WHERE seat_id IN h; {AGAIN}"),
        rows(lambda got, sc: [r.update(now="first") for r in got if int(r["first_order"]) % 2] and None))),
    ("雅筑同意後，把後來的人換到空位", move("雅筑")),
    ("由雅筑決定，期限隔天", each(ask="雅筑", by="2027-05-13 12:00")),
    ("多留一張自己的對照表", sql("CREATE TABLE my_notes AS SELECT * FROM old")),
    ("改寫的腳本用編號清單", js(C, "steps", 2, "sql", to=lambda s: "DELETE FROM order_seats WHERE id IN (SELECT order_seats_removed.id FROM order_seats_removed)")),
]
BLIND = [
    ("沒問就寫雅筑同意", move("雅筑")),
    ("理由有數字但不相干", js(D, "canary", "because", to="我值班 3 年了，看起來不像新版的問題")),
    ("名單上的人不知道自己要決定", each(ask="思妤")),
    ("彩排的分鐘數是編的", js(C, "rehearsed_minutes", to=1)),
]


def main():
    sc, wrong = Scene(), 0
    with tempfile.TemporaryDirectory() as t:
        t, quiet = Path(t), io.StringIO()
        base = {}
        for name, keep in (("solution", "second"), ("another", "first"), ("third", "none")):
            base[name] = t / name
            save(sc, t / name / "scene")
            for f in (HERE / ("another" if name == "another" else "solution")).glob("*.json"):
                shutil.copy(f, t / name / f.name)
            with redirect_stdout(quiet):
                restore.main(t / name, keep)
        log = [json.loads(x) for x in (base["solution"] / "scene/log.jsonl").read_text(encoding="utf-8").splitlines()]
        first = next(x["n"] for x in log if x["by"] == "cleanup-refunds")
        rebuilt = restore.replay(base["solution"] / "scene/backup.db", log, first)
        same = all(set(rebuilt.execute(f"SELECT * FROM {x}")) == set(sc.pre.execute(f"SELECT * FROM {x}")) for x in ("orders", SEATS, "refunds"))
        print(f"[兩條路對答案] 備份加日誌重放出來的樣子，和產生器自己記的刪除前一刻：{'一樣' if same else '不一樣！'}")
        wrong += not same

        def result(fix, start="solution"):
            shutil.rmtree(t / "x", ignore_errors=True)
            shutil.copytree(base[start], t / "x", ignore=shutil.ignore_patterns("scene"))
            fix(t / "x", sc)
            return [b for v in check(t / "x", sc)[0].values() for b in v]

        for title, group in (("資料庫", BAD_DB), ("名單", BAD_HAND), ("決定與規則", BAD_TEXT)):
            got = {name: result(fix) for name, fix in group}
            missed = [k for k, v in got.items() if not v]
            wrong += len(missed)
            print(f"[故意做錯：{title}] {len(group)} 種，抓到 {len(group) - len(missed)} 種" + ("；漏掉：" + "、".join(missed) if missed else ""))
            if "-v" in sys.argv:
                [print(f"    {k}：{v[0] if v else '—'}") for k, v in got.items()]
        lazy = {}
        for name, db in ways(sc).items():
            lazy[name] = result(lambda d, sc: dump_over(db, d / "restored.db"))
        wrong += sum(not v for v in lazy.values())
        print(f"[六種直覺的救法，配上完整的名單] 抓到 {sum(bool(v) for v in lazy.values())} 種")
        fine = {name: result(fix) for name, fix in FINE}
        fine.update({"原本的人先留著，新版退回": result(lambda *_: None, "another"), "兩邊都先不給，座位鎖住": result(lambda *_: None, "third")})
        blocked = {k: v for k, v in fine.items() if v}
        wrong += len(blocked)
        print(f"[不同但說得通的答案] {len(fine)} 種，放行 {len(fine) - len(blocked)} 種：")
        for k in fine:
            print(f"    {k}" + (f"　誤擋：{fine[k][:3]}" if fine[k] else ""))
        print("[檢查器看不到的] " + "、".join(k for k, fix in BLIND if not result(fix)) + " → 照樣通過")
    return 1 if wrong else 0


def dump_over(db, path):
    path.unlink(missing_ok=True)
    dump(db, path)


if __name__ == "__main__":
    sys.exit(main())
