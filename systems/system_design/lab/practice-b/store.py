"""把讀者的 schema.sql、queries.sql 放進 SQLite 真的跑一次：答案對不對、會不會整張掃、重複的事件擋不擋得住。
資料是 Ch 9 的縮小版，另外加進三種真實世界會有的情況：三個月前建單今天才有動靜、同一天第二次配送、同一批內容重送。
SQLite 沒有分割表，所以「要翻幾份」是看查詢有沒有寫出分割欄位，再乘上份數。"""
import re
import sqlite3
import sys
from functools import lru_cache

sys.path.insert(0, ".")
from ch09.pages import steps
from sdlab import db

BIG, SMALL, DAY = 3, 150, ("2026-12-20", "2026-12-21")          # 大一點的店、很小的店、會計要對的那一天
SPLITS = ("parcel_month", "received_month", "occurred_month", "tenant_id")
HOT = ("Q1", "Q2", "Q3")                                        # 檔期每秒幾十到幾百次的查詢
QUERIES = ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6")
FREE, PER_ROW = 100, 40                                         # 每個查詢 100 步，加上每回傳一列 40 步，再多就是在翻不要的資料


@lru_cache(maxsize=1)
def sample():
    """(包裹, 事件, 重送的事件)。事件：編號、包裹、租戶、狀態、發生、收到、地點、建單月份。"""
    con = db.build(parcels=5_000); P = con.execute("SELECT * FROM parcels").fetchall()
    E = [list(r) for r in con.execute("SELECT parcel_id, tenant_id, status, occurred_at, received_at, location FROM events")]
    for i in range(12):                                         # 八月建單，十二月下旬才送達或退回
        pid = 9_000 + i; ten = BIG if i < 6 else SMALL
        P.append((pid, ten, f"OLD{i:06d}", 3, f"收件人{pid}", "0900000000", 500, "2026-08-15 10:00:00"))
        E.append([pid, ten, "delivered" if i % 2 else "returned", f"2026-12-20 1{i % 6}:30:00", f"2026-12-29 1{i % 6}:45:00", "站001"])
    for pid in range(1, 41):                                    # 早上沒人在，下午再送一次
        ten = P[pid - 1][1]
        for h in ("09:10", "17:40"): E.append([pid, ten, "out_for_delivery", f"2026-12-29 {h}:00", f"2026-12-29 {h}:30", "站002"])
    month = {p[0]: p[7][:7] for p in P}; E.sort(key=lambda r: r[4])
    E = [(i, *r, month[r[0]]) for i, r in enumerate(E, 1)]
    again = [(len(E) + i, *r[1:5], "2027-01-02 09:00:00", *r[6:]) for i, r in enumerate(E[-300:], 1)]    # 換了檔名，跨月才又收到
    return P, E, again


def truth():
    """六個查詢的正確答案，用 Python 從原始資料算，不經過讀者的 SQL。"""
    P, E, _ = sample(); one = sorted((e for e in E if e[1] == 7), key=lambda e: e[4]); last = one[-1]; mid = E[len(E) // 2][0]
    args = dict(parcel=7, month="2026-12", at=last[4], status=last[3], tenant=BIG, day=DAY[0], next=DAY[1], after=mid); mine = dict(args, tenant=last[2])
    feed = lambda t: [e[0] for e in E if e[2] == t and e[0] > mid][:500]
    return {"Q1": (mine, [(e[3], e[4], e[6]) for e in one]), "Q2": (mine, [(last[3], last[4])]), "Q3": (mine, [(1,)]),
            "Q4": (args, [(p[0],) for p in sorted((p for p in P if p[1] == BIG), key=lambda p: p[7], reverse=True)[:50]]),
            "Q5": (args, sorted((e[1],) for e in E if e[2] == BIG and e[3] == "delivered" and DAY[0] <= e[4] < DAY[1])),
            "Q6": (dict(args, tenant=SMALL), [(i,) for i in feed(SMALL)]), "Q6 大店": (args, [(i,) for i in feed(BIG)])}


def to_sqlite(sql):
    """PostgreSQL 的 INCLUDE 在 SQLite 沒有。把搭便車的欄位接在後面；唯一索引另外用觸發器守住真正的鍵，重複的安靜略過。"""
    def fix(m):
        unique, name, tab, cols, extra = m.groups(); out = f"CREATE INDEX {name} ON {tab}({cols}, {extra})"
        if unique:
            same = " AND ".join(f"{c.strip()}=NEW.{c.strip()}" for c in cols.split(","))
            out += f";\nCREATE TRIGGER {name}_u BEFORE INSERT ON {tab} WHEN EXISTS(SELECT 1 FROM {tab} WHERE {same}) BEGIN SELECT RAISE(IGNORE); END"
        return out
    return re.sub(r"CREATE\s+(UNIQUE\s+)?INDEX\s+(\w+)\s+ON\s+(\w+)\s*\(([^)]*)\)\s*INCLUDE\s*\(([^)]*)\)", fix, sql, flags=re.I)


def uniques(con, sql):
    """events 上每一條唯一規則的欄位（不含 INCLUDE 的欄位，也不含主鍵）。"""
    found = [[c.strip() for c in m[1].split(",")] for m in re.finditer(r"CREATE\s+UNIQUE\s+INDEX\s+\w+\s+ON\s+events\s*\(([^)]*)\)", sql, flags=re.I)]
    for _, name, uniq, origin, _ in con.execute("PRAGMA index_list(events)"):
        if uniq and origin == "u": found.append([r[2] for r in con.execute(f"PRAGMA index_info({name})")])
    return found


def fill(con, table, rows, names):
    """照欄名放資料；讀者多加的欄位留給預設值。"""
    have = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]; use = [n for n in names if n in have]
    if not have: raise sqlite3.OperationalError(f"沒有 {table} 這張表")
    pick = [names.index(n) for n in use]
    con.executemany(f"INSERT OR IGNORE INTO {table}({','.join(use)}) VALUES({','.join('?' * len(use))})", [[r[i] for i in pick] for r in rows])


def parse(text):
    """queries.sql：每段以 -- Q1 開頭。"""
    parts = re.split(r"^--\s*(Q\d)\b.*$", text, flags=re.M)
    return {k: re.sub(r"--.*", "", v).strip().rstrip(";") for k, v in zip(parts[1::2], parts[2::2])}


E_NAMES = ["id", "parcel_id", "tenant_id", "status", "occurred_at", "received_at", "location", "parcel_month", "raw", "received_month", "occurred_month"]
P_NAMES = ["id", "tenant_id", "tracking_no", "carrier", "recipient", "phone", "cod_amount", "created_at", "parcel_month"]
wide = lambda rows: [(*e, "原始訊息", e[5][:7], e[4][:7]) for e in rows]


def with_policy(sql):
    """列級安全會替每個查詢加上租戶條件。索引裡沒有 tenant_id，就得回主表看那一列屬於誰。"""
    return sql if re.search(r"\btenant_id\s*=", sql) else re.sub(r"\bWHERE\b", "WHERE tenant_id = :tenant AND", sql, count=1, flags=re.I)


@lru_cache(maxsize=None)
def examine(schema, queries, split, parts, policy=False):
    """回傳 (問題清單, 事實)。事實給 flow.py 用：Q1 有沒有涵蓋、索引的分量、events 有哪些欄位。"""
    bad, facts = [], {"covered": False, "index_weight": 0.0, "raw_in_row": False, "touch": {}, "steps": {}, "plan": {}, "tables": ()}
    P, E, again = sample(); con = sqlite3.connect(":memory:")
    try:
        con.executescript(to_sqlite(schema)); fill(con, "parcels", [(*p, p[7][:7]) for p in P], P_NAMES); fill(con, "events", wide(E), E_NAMES); con.execute("ANALYZE")
    except sqlite3.Error as e: return [f"schema.sql 建不起來：{e}"], facts
    cols = {t: {r[1]: r[3] for r in con.execute(f"PRAGMA table_info({t})")} for (t,) in con.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    facts["tables"], facts["raw_in_row"] = tuple(cols), "raw" in cols["events"]
    if split != "none" and split not in cols["events"]: bad.append(f"events 沒有 {split} 這一欄，沒辦法照它切")
    for t in ("parcels", "events"):
        if not cols[t].get("tenant_id"): bad.append(f"{t}.tenant_id 可以是空的：沒有主人的資料，隔離和刪除都管不到")
    for t, c in cols.items():
        if t != "parcels" and {"phone", "recipient"} & set(c): bad.append(f"{t} 也存了姓名或電話：期限到了只清 parcels，這裡會留下來")
    n = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    if n < len(E): bad.append(f"唯一鍵太粗，正常資料就被吃掉 {len(E) - n} 筆（同一天的第二次配送也是真的）")
    fill(con, "events", wide(again), E_NAMES); more = con.execute("SELECT COUNT(*) FROM events").fetchone()[0] - n
    if more: bad.append(f"同樣內容換檔名再送一次，{len(again)} 筆裡又存進 {more} 筆：會再通知一次（INC-01、INC-09）")
    con.execute("DELETE FROM events WHERE id>?", (len(E),))
    for u in uniques(con, schema):
        if split != "none" and split not in u: bad.append(f"唯一鍵 ({', '.join(u)}) 沒有 {split}：PostgreSQL 的分割表會拒絕建立")
    stat = {i: int(s.split()[0]) for t, i, s in con.execute("SELECT tbl, idx, stat FROM sqlite_stat1") if t == "events" and i}
    facts["index_weight"] = sum(stat.values()) / len(E)          # 只收一部分列的索引，只算那一部分
    q = parse(queries); right = truth()
    if policy: q = {k: with_policy(v) for k, v in q.items()}
    for k in QUERIES:
        if not q.get(k): bad.append(f"queries.sql 沒有 {k}"); continue
        for name in [x for x in right if x.split()[0] == k]:
            args, want = right[name]
            try: got = con.execute(q[k], args).fetchall(); plan = db.plan(con, q[k], args); s = steps(con, q[k], args)
            except sqlite3.Error as e: bad.append(f"{k} 跑不起來：{e}"); break
            width = len(want[0]); same = [r[:width] for r in got]
            if k == "Q5": same.sort()
            if same != want: bad.append(f"{name} 答案不對：應有 {len(want)} 列，拿到 {len(got)} 列" + ("，建單在很久以前、今天才有動靜的包裹不見了" if k in ("Q5", "Q6") and len(got) < len(want) else ""))
            facts["steps"][name], facts["plan"][name] = s, "；".join(plan)
            if any(re.match(r"SCAN (events|parcels)", p) for p in plan): bad.append(f"{name} 會從頭掃整張表：{plan[0]}")
            elif s > FREE + PER_ROW * max(1, len(got)): bad.append(f"{name} 回傳 {len(got)} 列卻走了 {s:,} 步：索引沒有縮小到要的那一段")
        pruned = split == "none" or re.search(rf"\b{split}\s*=", q[k]); facts["touch"][k] = 1 if pruned or k == "Q4" else parts
        if k in HOT and facts["touch"][k] > 1: bad.append(f"{k} 沒有寫出 {split}，每次要翻 {parts} 份")
        used = re.search(r"events USING (?:COVERING )?INDEX (\w+)", facts["plan"].get(k, ""))
        if k == "Q6" and used and "id" not in [r[2] for r in con.execute(f"PRAGMA index_info({used[1]})")]:
            bad.append("Q6 用的索引沒有寫出 id：SQLite 會偷偷附上列號，PostgreSQL 不會")
    if policy and "COVERING INDEX" not in facts["plan"].get("Q1", "") and "tenant_id=" not in parse(queries).get("Q1", "").replace(" ", ""):
        raw = parse(queries).get("Q1")
        facts["policy_hurts"] = bool(raw) and "COVERING INDEX" in "；".join(db.plan(con, raw, right["Q1"][0]))
    facts["covered"] = "COVERING INDEX" in facts["plan"].get("Q1", "")
    return bad, facts
