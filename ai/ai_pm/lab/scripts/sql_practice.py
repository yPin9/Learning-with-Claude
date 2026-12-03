#!/usr/bin/env python3
"""Ch 39「用 SQL 回答產品問題」：抽 10 列小樣本、建小樣本資料庫、在樣本與全量各跑一次 SQL 並對照手算。

  uv run python scripts/sql_practice.py samples              # 從 data/events.db 抽樣，寫 data/sql_samples/qN.csv
  uv run python scripts/sql_practice.py build-db q3 /tmp/q3.db   # 用 q3.csv 建一個和 events.db 同結構的小資料庫
  uv run python scripts/sql_practice.py schema-slice /tmp/schema.md  # 從 data/README.md 切出表結構說明（給 Claude 的唯一資料）
  uv run python scripts/sql_practice.py check                # 參考 SQL 與 Claude 的 SQL，在樣本與全量各跑一次並對照

抽樣條件是寫死的主鍵清單（QUESTIONS 的 ids），同一個 events.db 每次抽出一樣的 10 列。
小樣本資料庫：主表只放這 10 列；tenants、users、rooms、pilot_assignments 只放這 10 列參照到的鍵；
其他表保留結構但是空的；metric_events view 與 _meta 照搬。SQL 一律用 /usr/bin/sqlite3（作者環境 3.51.0）跑。
手算答案在 data/sql_samples/expected.json（寫在跑任何 SQL 之前）。
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
DB = LAB / "data" / "events.db"
SAMPLES = LAB / "data" / "sql_samples"
SQLITE = "/usr/bin/sqlite3"
CLAUDE_RUN = LAB / "runs" / "ch39_claude_sql"

# 每一題：主表、主鍵、抽樣的主鍵清單（固定）、參考 SQL、抽這幾列的理由（寫進 sql-practice.md 的也是這些）
QUESTIONS = {
    "q1": {"title": "11 月預約漏斗（依裝置，以 session 計）", "table": "events", "pk": "event_id",
           "ids": [24557, 24561, 24563, 24564, 36819, 36820, 36821, 36822, 36823, 36901],
           "ref": "sql/ch39_q1_funnel_by_device.sql",
           "why": "10-31 晚上的進頁（不屬於 11 月）、只有取消事件的 session、11-30 的手機 session（含 App 5.4.0 重複送出的 room_filter_used）"},
    "q2": {"title": "幽靈預約率依提前天數", "table": "bookings", "pk": "booking_id",
           "ids": ["B000045", "B000049", "B000256", "B000314", "B000386", "B000739", "B000740", "B001365",
                   "B003811", "B004960"],
           "ref": "sql/ch39_q2_ghost_by_lead.sql",
           "why": "三種狀態都有；兩筆「日期差和時間差落在不同組」的預約（B000256 晚上訂隔天、B003811 日期差 7 天但不滿 7×24 小時）"},
    "q3": {"title": "10 月註冊者的第 2 週留存（第 7–13 天）", "table": "events", "pk": "event_id",
           "ids": [12055, 13537, 15038, 16643, 19192, 19252, 24177, 25217, 26071, 26862],
           "ref": "sql/ch39_q3_oct_cohort_week2.sql",
           "why": "第 13 天下午的進頁、第 7 天的報到事件（不是進頁）、第 15 天的進頁、9-30 與 11-01 註冊的人（不屬於 10 月同期群）"},
    "q4": {"title": "每家租戶 11 月預約最多的前 2 間會議室（window function）", "table": "bookings", "pk": "booking_id",
           "ids": ["B004188", "B004286", "B004289", "B004291", "B004294", "B004305", "B004324", "B004325",
                   "B004580", "B006215"],
           "ref": "sql/ch39_q4_top_rooms_window.sql",
           "why": "同數並列（T01 的 Seoul 與 Taipei、T21 的 Seoul 與 Tokyo）、取消的預約、10-30 建立的預約、11-30 建立的預約、兩家租戶有同名的房間"},
    "q5": {"title": "試點對照：預約轉換率的差中差", "table": "metric_events", "pk": "event_id",
           "ids": [59, 133, 136, 224, 227, 37614, 37618, 37623, 37627, 37628],
           "ref": "sql/ch39_q5_pilot_did.sql",
           "why": "treatment（T01）與 control（T02）各有基準期與試點期的 session，加上一家沒參加試點的租戶（T06）"},
    # 以下是追加題（前五題 Claude 全對之後才設計的，見 artifacts/sql-practice.md 的「追加題」）
    "q6": {"title": "海外同事的會議落在當地非上班時間的比例（時區與夏令時間）", "table": "bookings", "pk": "booking_id",
           "ids": ["B000066", "B000587", "B000672", "B000892", "B001407", "B001464", "B002413", "B003476",
                   "B004401", "B005703"],
           "ref": "sql/ch39_q6_offhours_local_time.sql",
           "why": "倫敦在 10-25 夏令時間結束前後各兩筆（B000672、B002413 在 BST，B004401、B005703 在 GMT）、紐約一筆、首爾與東京剛好 18:00 開始的、一筆台北使用者（不算海外）"},
    "q7": {"title": "進頁到預約成立的秒數中位數，依裝置（MET-13 的分群版）", "table": "events", "pk": "event_id",
           "ids": [5, 100, 103, 105, 107, 148, 151, 441, 444, 448],
           "ref": "sql/ch39_q7_median_time_to_book.sql",
           "why": "四個訂成的 session（偶數筆，中位數要取中間兩筆平均）、一個 session 訂了兩筆（要取第一筆）、一個只進頁沒訂成的 session"},
    "q8": {"title": "訂錯重訂率：房名和海外據點同名 vs 其他", "table": "bookings", "pk": "booking_id",
           "ids": ["B000045", "B000049", "B000314", "B000386", "B000388", "B000491", "B000492", "B000493",
                   "B001633", "B001634"],
           "ref": "sql/ch39_q8_rebook_by_room_naming.sql",
           "why": "T01 的 Taipei 會議室（offices 第一個是 Taipei，但那是台灣辦公室，不是海外據點）、一筆取消後被重訂兩次的預約（B000491）、取消了但沒重訂的預約（B000314）"},
    "q9": {"title": "11 月第一週每天的過去 7 天活躍使用者數（滾動視窗）", "table": "events", "pk": "event_id",
           "ids": [21722, 21937, 22593, 23407, 23453, 24118, 25251, 25949, 26426, 27355],
           "ref": "sql/ch39_q9_rolling_7day_users.sql",
           "why": "同一租戶（T28）8 個人：10-26 的進頁（剛好落在 11-01 視窗的第一天）、同一人在視窗內進頁三次（U01665）、只有報到事件的人（U01657）、10-31～11-01 週末沒有任何事件"},
    "q10": {"title": "試點期幽靈預約率，依組別與建立方式（一句話 vs 表單）", "table": "metric_events", "pk": "event_id",
            "ids": [37618, 37673, 38038, 38586, 38587, 38596, 38627, 38689, 38932, 39040],
            "ref": "sql/ch39_q10_pilot_ghost_by_via.sql",
            "why": "五筆試點期的預約、各兩個事件（建立＋結局）：control 一筆被釋放、一筆取消；treatment 一句話訂的一筆被釋放、一筆有報到，表單訂的一筆有報到"},
}


def sql_cli(db: pathlib.Path, sql: str, mode: str = "-json") -> str:
    p = subprocess.run([SQLITE, mode, str(db)], input=sql, capture_output=True, text=True)
    if p.returncode != 0 or p.stderr.strip():
        raise RuntimeError(p.stderr.strip() or f"exit {p.returncode}")
    return p.stdout


def sample_rows(qid: str) -> tuple[list[str], list[list]]:
    q = QUESTIONS[qid]
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    marks = ",".join("?" * len(q["ids"]))
    if q["table"] == "metric_events":  # 跨兩張表：多一欄 source_table 記這列來自 events 還是 pilot_events
        sql = (f"SELECT 'events' AS source_table, * FROM events WHERE event_id IN ({marks}) UNION ALL "
               f"SELECT 'pilot_events', * FROM pilot_events WHERE event_id IN ({marks}) ORDER BY event_id")
        cur = con.execute(sql, q["ids"] * 2)
    else:
        cur = con.execute(f"SELECT * FROM {q['table']} WHERE {q['pk']} IN ({marks}) ORDER BY {q['pk']}", q["ids"])
    cols = [d[0] for d in cur.description]
    rows = [list(r) for r in cur]
    con.close()
    if len(rows) != 10:
        raise SystemExit(f"{qid}: 抽到 {len(rows)} 列，不是 10 列")
    return cols, rows


def cmd_samples(_a) -> int:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    for qid in QUESTIONS:
        cols, rows = sample_rows(qid)
        with open(SAMPLES / f"{qid}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            w.writerows(rows)
        print(f"data/sql_samples/{qid}.csv  {len(rows)} 列")
    return 0


def read_sample(qid: str) -> tuple[list[str], list[list]]:
    with open(SAMPLES / f"{qid}.csv", newline="", encoding="utf-8") as f:
        r = list(csv.reader(f))
    return r[0], r[1:]


def build_db(qid: str, out: pathlib.Path) -> None:
    if out.exists():
        out.unlink()
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dst = sqlite3.connect(out)
    objs = src.execute("SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
                       "ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, rowid").fetchall()
    for _t, _n, ddl in objs:
        dst.execute(ddl)
    dst.executemany("INSERT INTO _meta VALUES (?, ?)", src.execute("SELECT * FROM _meta"))
    cols, rows = read_sample(qid)
    table = QUESTIONS[qid]["table"]
    ints = {"event_id", "checked_in", "has_remote_tz", "attendees"}

    def conv(c, v):
        if v == "":
            return None
        return int(v) if c in ints else v

    if table == "metric_events":
        for r in rows:
            d = dict(zip(cols, r))
            t = d.pop("source_table")
            dst.execute(f"INSERT INTO {t} ({','.join(d)}) VALUES ({','.join('?' * len(d))})",
                        [conv(c, v) for c, v in d.items()])
    else:
        dst.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        [[conv(c, v) for c, v in zip(cols, r)] for r in rows])
    # 維度表：只放樣本參照到的鍵
    tenants = {r[cols.index("tenant_id")] for r in rows}
    users = {r[cols.index("user_id")] for r in rows}
    for t, key, vals in (("tenants", "tenant_id", tenants), ("users", "user_id", users),
                         ("rooms", "tenant_id", tenants), ("pilot_assignments", "tenant_id", tenants)):
        marks = ",".join("?" * len(vals))
        data = src.execute(f"SELECT * FROM {t} WHERE {key} IN ({marks})", sorted(vals)).fetchall()
        if data:
            dst.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(data[0]))})", data)
    dst.commit()
    dst.close()
    src.close()


def cmd_build_db(a) -> int:
    build_db(a.q, pathlib.Path(a.out))
    print(a.out)
    return 0


def schema_slice() -> str:
    """data/README.md 從「## 兩段期間」到「## 合成方式」之前：期間、表與欄位。不含合成方式、刻意放的訊號、查詢索引。"""
    text = (LAB / "data" / "README.md").read_text(encoding="utf-8")
    start = text.index("## 兩段期間")
    end = text.index("## 合成方式")
    head = ("# events.db 表結構說明\n\n> 摘自 data/README.md 的「兩段期間」與「表與欄位」兩節，原文未改。"
            "資料庫是 SQLite；所有時間欄位都是台北時間字串。\n\n")
    return head + text[start:end].rstrip() + "\n"


def cmd_schema_slice(a) -> int:
    pathlib.Path(a.out).write_text(schema_slice(), encoding="utf-8")
    print(a.out)
    return 0


def norm(rows: list[dict] | list[list], cols: list[str] | None = None) -> list[tuple]:
    out = []
    for r in rows:
        vals = list(r.values()) if isinstance(r, dict) else list(r)
        t = []
        for v in vals:
            if isinstance(v, float):
                v = round(v, 1)
                if v == int(v):
                    v = float(int(v))
            elif isinstance(v, int) and not isinstance(v, bool):
                v = float(v)
            t.append(v)
        out.append(tuple(t))
    return out


def run_json(db: pathlib.Path, sql: str) -> tuple[list[str], list[dict]] | tuple[None, str]:
    try:
        raw = sql_cli(db, sql)
    except RuntimeError as e:
        return None, str(e)
    rows = json.loads(raw) if raw.strip() else []
    cols = list(rows[0].keys()) if rows else []
    return cols, rows


def claude_sql_path(qid: str) -> pathlib.Path:
    return CLAUDE_RUN / qid / "claude.sql"


def extract_sql(result_md: str) -> str:
    """從 Claude 的回覆取出第一個 ```sql 區塊，原文不改。"""
    m = re.search(r"```sql\s*\n(.*?)```", result_md, re.S)
    if not m:
        raise SystemExit("回覆裡找不到 ```sql 區塊")
    return m.group(1)


def cmd_extract(a) -> int:
    d = CLAUDE_RUN / a.q
    sql = extract_sql((d / "result.md").read_text(encoding="utf-8"))
    p = d / "claude.sql"
    if p.exists() and p.read_text(encoding="utf-8") != sql:
        raise SystemExit(f"{p} 已存在且內容不同（凍結）")
    p.write_text(sql, encoding="utf-8")
    print(p.relative_to(LAB))
    return 0


def cmd_check(a) -> int:
    expected = json.loads((SAMPLES / "expected.json").read_text(encoding="utf-8"))
    qids = a.q or list(QUESTIONS)
    report = {}
    with tempfile.TemporaryDirectory() as td:
        for qid in qids:
            q = QUESTIONS[qid]
            sdb = pathlib.Path(td) / f"{qid}.db"
            build_db(qid, sdb)
            ref_sql = (LAB / q["ref"]).read_text(encoding="utf-8")
            exp = norm(expected[qid]["rows"])
            r_cols, r_sample = run_json(sdb, ref_sql)
            r_cols_f, r_full = run_json(DB, ref_sql)
            entry = {"title": q["title"],
                     "ref_sample_equals_hand": r_cols is not None and norm(r_sample) == exp
                     and r_cols == expected[qid]["columns"],
                     "ref_full": r_full}
            cp = claude_sql_path(qid)
            if cp.exists():
                c_sql = cp.read_text(encoding="utf-8")
                c_cols, c_sample = run_json(sdb, c_sql)
                c_cols_f, c_full = run_json(DB, c_sql)
                entry["claude_sample"] = c_sample
                entry["claude_full"] = c_full
                entry["claude_sample_equals_hand"] = c_cols is not None and norm(c_sample) == exp
                entry["claude_full_equals_ref"] = c_cols_f is not None and norm(c_full) == norm(r_full)
                entry["claude_columns_as_asked"] = c_cols == expected[qid]["columns"]
            report[qid] = entry
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0
    bad = 0
    for qid, e in report.items():
        line = f"{qid} {e['title']}\n  參考 SQL 在小樣本 = 手算：{'是' if e['ref_sample_equals_hand'] else '否'}"
        bad += not e["ref_sample_equals_hand"]
        if "claude_sample" in e:
            line += (f"\n  Claude 的 SQL：欄位照題目＝{'是' if e['claude_columns_as_asked'] else '否'}；"
                     f"小樣本 = 手算：{'是' if e['claude_sample_equals_hand'] else '否'}；"
                     f"全量 = 參考 SQL：{'是' if e['claude_full_equals_ref'] else '否'}")
        else:
            line += "\n  Claude 的 SQL：尚未凍結"
        print(line)
    return 1 if bad else 0


def tz_offhours_python() -> list[tuple]:
    """Q6 的獨立核對：用 Python zoneinfo（IANA 時區資料庫）把台北時間換成預約人當地時間，不靠 SQL 裡寫死的切換時刻。"""
    import datetime as dt
    from zoneinfo import ZoneInfo
    tpe = ZoneInfo("Asia/Taipei")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    agg: dict[str, list[int]] = {}
    for start, tz in con.execute("SELECT b.start_ts, u.office_tz FROM bookings b JOIN users u ON u.user_id = b.user_id "
                                 "WHERE u.office_tz <> 'Asia/Taipei'"):
        local = dt.datetime.fromisoformat(start).replace(tzinfo=tpe).astimezone(ZoneInfo(tz))
        off = not (9 <= local.hour < 18)
        a = agg.setdefault(tz, [0, 0])
        a[0] += 1
        a[1] += off
    con.close()
    return [(tz, float(n), float(k), round(100.0 * k / n, 1)) for tz, (n, k) in sorted(agg.items())]


def cmd_tzcheck(_a) -> int:
    py = tz_offhours_python()
    _cols, rows = run_json(DB, (LAB / QUESTIONS["q6"]["ref"]).read_text(encoding="utf-8"))
    same = norm(rows) == py
    print("zoneinfo：", py)
    print("參考 SQL：", norm(rows))
    print("一致" if same else "不一致")
    return 0 if same else 1


def cmd_counter(a) -> int:
    """作者寫的反例（sql/ch39_counterexamples/qN_*.sql）：確認小樣本真的抓得到錯——反例在小樣本上的答案必須和手算不同。"""
    expected = json.loads((SAMPLES / "expected.json").read_text(encoding="utf-8"))
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        for f in sorted((LAB / "sql" / "ch39_counterexamples").glob("q*.sql")):
            qid = re.match(r"q\d+", f.name).group(0)
            expect_caught = "cancel_out" not in f.name  # 刻意保留的「兩個錯互相抵消」例子：小樣本抓不到
            if a.q and qid not in a.q:
                continue
            sdb = pathlib.Path(td) / f"{qid}.db"
            build_db(qid, sdb)
            sql = f.read_text(encoding="utf-8")
            _c, srows = run_json(sdb, sql)
            _c2, frows = run_json(DB, sql)
            _c3, ref_full = run_json(DB, (LAB / QUESTIONS[qid]["ref"]).read_text(encoding="utf-8"))
            caught = _c is None or norm(srows) != norm(expected[qid]["rows"])
            full_diff = _c2 is None or norm(frows) != norm(ref_full)
            bad += caught != expect_caught or not full_diff
            note = "" if expect_caught else "（預期抓不到：兩個錯在樣本上互相抵消）"
            print(f"{f.relative_to(LAB)}：小樣本抓到＝{'是' if caught else '否'}{note}；全量和參考不同＝{'是' if full_diff else '否'}")
    return 1 if bad else 0


def cmd_show(a) -> int:
    """印出某支 SQL 在小樣本與全量的表格輸出（-header -column），給凍結與教材用。"""
    q = QUESTIONS[a.q]
    sql_path = pathlib.Path(a.sql) if a.sql else LAB / q["ref"]
    sql = sql_path.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        sdb = pathlib.Path(td) / f"{a.q}.db"
        build_db(a.q, sdb)
        for label, db in (("sample", sdb),) + ((("full", DB),) if not a.sample_only else ()):
            print(f"-- {label}：{sql_path.resolve().relative_to(LAB) if sql_path.resolve().is_relative_to(LAB) else sql_path}"
                  f" on {'data/sql_samples/' + a.q + '.csv（小樣本資料庫）' if label == 'sample' else 'data/events.db'}")
            try:
                print(sql_cli(db, sql, "-box").rstrip() or "（沒有列）")
            except RuntimeError as e:
                print(f"錯誤：{e}")
            print()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("samples").set_defaults(f=cmd_samples)
    b = sub.add_parser("build-db")
    b.add_argument("q")
    b.add_argument("out")
    b.set_defaults(f=cmd_build_db)
    s = sub.add_parser("schema-slice")
    s.add_argument("out")
    s.set_defaults(f=cmd_schema_slice)
    e = sub.add_parser("extract", help="從 runs/ch39_claude_sql/qN/result.md 取出 claude.sql")
    e.add_argument("q")
    e.set_defaults(f=cmd_extract)
    c = sub.add_parser("check")
    c.add_argument("q", nargs="*")
    c.add_argument("--json", action="store_true")
    c.set_defaults(f=cmd_check)
    sub.add_parser("tzcheck", help="Q6：用 Python zoneinfo 獨立核對參考 SQL 的全量答案").set_defaults(f=cmd_tzcheck)
    ce = sub.add_parser("counter", help="作者寫的反例：確認小樣本抓得到錯")
    ce.add_argument("q", nargs="*")
    ce.set_defaults(f=cmd_counter)
    sh = sub.add_parser("show")
    sh.add_argument("q")
    sh.add_argument("--sql", help="預設是參考 SQL")
    sh.add_argument("--sample-only", action="store_true", help="只跑小樣本（例如 sql/ch39_q4_trace.sql 會印出整張表）")
    sh.set_defaults(f=cmd_show)
    a = ap.parse_args()
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
