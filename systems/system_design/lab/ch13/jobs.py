"""用一張資料庫表當佇列：排入、取走（租一段時間）、完成、失敗重來、放棄。時間由呼叫端傳入，方便重現。
SQLite 一次只有一個寫入者，所以取走不會撞在一起；PostgreSQL 要在子查詢加 FOR UPDATE SKIP LOCKED。"""
import sqlite3

TABLE = """CREATE TABLE jobs(id INTEGER PRIMARY KEY, parcel INTEGER NOT NULL, body TEXT NOT NULL, put_at REAL NOT NULL,
  visible_at REAL NOT NULL, tries INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'waiting', error TEXT);
CREATE INDEX jobs_waiting ON jobs(id) WHERE state = 'waiting';"""
ANY = "visible_at <= :now"                                                                   # 誰有空就拿下一則能拿的
STRICT = "visible_at <= :now AND id = (SELECT min(id) FROM jobs WHERE state = 'waiting')"     # 前一則沒完，後面全部等
PER_PARCEL = """visible_at <= :now AND NOT EXISTS
  (SELECT 1 FROM jobs p WHERE p.parcel = jobs.parcel AND p.state = 'waiting' AND p.id < jobs.id)"""   # 只在同一件包裹內排隊


def open_db(path=":memory:"):
    con = sqlite3.connect(path); con.executescript(TABLE + "CREATE INDEX jobs_parcel ON jobs(parcel, id) WHERE state = 'waiting';"); return con


def put(con, parcel, body, now): return con.execute("INSERT INTO jobs(parcel, body, put_at, visible_at) VALUES(?,?,?,?)", (parcel, body, now, now)).lastrowid


def take(con, now, lease, order=ANY):
    """拿一則，租 lease 秒。期限內沒有回報完成，就會再被別人拿走。沒有能拿的回傳 None。"""
    return con.execute(f"""UPDATE jobs SET visible_at = :now + :lease, tries = tries + 1
        WHERE id = (SELECT id FROM jobs WHERE state = 'waiting' AND {order} ORDER BY id LIMIT 1)
        RETURNING id, parcel, body, tries""", dict(now=now, lease=lease)).fetchone()


def done(con, job): con.execute("UPDATE jobs SET state = 'done' WHERE id = ?", (job,))


def fail(con, job, now, wait, error, max_tries=None):
    """沒做成：wait 秒後再試；試滿 max_tries 次就移到死信，留下原因。"""
    con.execute("""UPDATE jobs SET visible_at = :now + :wait, error = :error,
        state = CASE WHEN :cap IS NOT NULL AND tries >= :cap THEN 'dead' ELSE 'waiting' END WHERE id = :job""",
                dict(now=now, wait=wait, error=error, cap=max_tries, job=job))


def redrive(con, now):
    """修好原因之後，把死信放回去。回傳放回幾則。"""
    return con.execute("UPDATE jobs SET state = 'waiting', tries = 0, visible_at = ? WHERE state = 'dead'", (now,)).rowcount


def count(con): return dict(con.execute("SELECT state, count(*) FROM jobs GROUP BY state"))


def oldest(con, now):
    """最老一則等了幾秒。空的時候回傳 None，不回傳 0：沒有東西在等，和量不到，要分得出來。"""
    t = con.execute("SELECT min(put_at) FROM jobs WHERE state = 'waiting'").fetchone()[0]
    return None if t is None else now - t
