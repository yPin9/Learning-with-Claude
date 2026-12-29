"""真的 PostgreSQL，一台主要、一份副本：重演 INC-04 的建索引、有煞車的回填、副本上的長查詢撞上改表。"""
import sys
import threading
import time

from ch02.text import pad
from ch31.pgbox import Lab, Load, Session, SqlError, docker, shape

SEATS, ORDERS = 1_000_000, 200_000
LAG = "select extract(epoch from now() - pg_last_xact_replay_timestamp())"      # 在副本上問：重放到幾秒前的交易
OWED = "select pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) / 1e6 from pg_stat_replication"   # 在主要那台問：副本還欠多少 MB


def lag_of(session):
    """副本停在幾秒前。連不上或沒有資料就回傳 None，不能當成 0。前提是主要那台一直有人在寫。"""
    try:
        return float(session.sql(LAG))
    except (SqlError, ValueError):
        return None


def caught_up(on_b, on_a):
    """等到副本追上此刻的主要那台，回傳等了幾秒。"""
    t, target = time.monotonic(), on_a.sql("select pg_current_wal_lsn()")
    while on_b.sql(f"select pg_last_wal_replay_lsn() >= '{target}'") != "t":
        time.sleep(0.1)
        if time.monotonic() - t > 60:
            raise RuntimeError("副本 60 秒都沒有追上")
    return time.monotonic() - t


def index(a, s):
    print(f"[一、替 {SEATS // 10000} 萬筆的座位表加索引] 同時每秒 50 次正常的保留座位")
    hold = lambda rng: f"update seats set status = 'held' where id = {rng.randint(1, SEATS)}"
    worst = {}
    for name, how in (("CREATE INDEX", ""), ("CREATE INDEX CONCURRENTLY", "concurrently")):
        load = Load(a, hold)
        time.sleep(1)
        t = time.monotonic()
        s.sql(f"create index {how} seats_{how or 'plain'} on seats(session_name, status)")
        took = time.monotonic() - t
        time.sleep(0.5)
        done = load.end()
        worst[name] = max(d for _, d in done)
        print(f"  {pad(name, 27)}建了 {took:4.1f} 秒；{shape(done, 1)}")
    if not worst["CREATE INDEX"] > 1 > worst["CREATE INDEX CONCURRENTLY"]:
        sys.exit("和預期不同：一般的建法應該讓寫入等超過 1 秒，CONCURRENTLY 不應該")


class Brake:
    """每做完一批就看一眼：副本欠太多、前台變慢、看不到資料，都先停。停太久就放棄，交給人。"""

    def __init__(self, on_a, load, max_mb=4, max_wait=0.3, give_up=60.0):
        self.on_a, self.load, self.max_mb, self.max_wait, self.give_up = on_a, load, max_mb, max_wait, give_up
        self.why = set()

    def reason(self):
        owed, wait = self.on_a.sql(OWED), self.load.recent()
        if not owed or wait is None:
            return "看不到資料"
        if float(owed) > self.max_mb:
            return "副本欠太多"
        if wait > self.max_wait:
            return "前台變慢"

    def hold(self):
        t = time.monotonic()
        while r := self.reason():
            self.why.add(r)
            time.sleep(0.05)
            if time.monotonic() - t > self.give_up:
                raise RuntimeError(f"停了 {self.give_up:.0f} 秒還沒好（{r}），不再繼續")


FILL = "update {} set pay_state = case when paid then 'paid' else 'unpaid' end where {} and pay_state is null"


def backfill(a, b, s, table, size, brake):
    watcher, seen, stop = Session(b), [], threading.Event()
    caught_up(watcher, s)                            # 上一輪的落後先追完

    def watch():
        while not stop.wait(0.2):
            seen.append(lag_of(watcher))
    th = threading.Thread(target=watch)
    th.start()
    load = Load(a, lambda rng: f"update {table} set note = 'y' where id = {rng.randint(1, ORDERS)}")
    time.sleep(1)
    guard = Brake(s, load)
    t = time.monotonic()
    for at in range(0, ORDERS, size):
        s.sql(FILL.format(table, f"id > {at} and id <= {at + size}"))
        if brake:
            guard.hold()
    took = time.monotonic() - t
    caught_up(watcher2 := Session(b), s)
    watcher2.close()
    done = load.end()
    stop.set()
    th.join()
    left = int(s.sql(f"select count(*) from {table} where pay_state is null"))
    if left:
        sys.exit(f"還有 {left} 筆沒有補到")
    watcher.close()
    return took, done, max(x for x in seen[5:] if x is not None), guard


def fills(a, b, s):
    print(f"[二、回填 {ORDERS // 10000} 萬筆訂單的新欄位] 同時每秒 50 次正常的更新；副本的運算能力故意限制得很小")
    lags = []
    for table, name, size, brake in (("o1", "一次改完", ORDERS, False), ("o2", "每批 5,000 筆，連續做", 5000, False), ("o3", "每批 5,000 筆，有煞車", 5000, True)):
        took, done, lag, g = backfill(a, b, s, table, size, brake)
        print(f"  {pad(name, 23)}做了 {took:4.1f} 秒；{shape(done, 0.2)}；副本最多落後 {lag:4.1f} 秒" + (f"；煞車原因：{'、'.join(sorted(g.why)) or '沒有踩過'}" if brake else ""))
        lags.append(lag)
    if not lags[2] < lags[1] * 0.7:
        sys.exit("和預期不同：有煞車的副本應該落後得比較少")


def on_replica(a, b, s):
    print("[三、副本上有一支 5 秒的報表在讀，主要那台加一個欄位]")
    report, look = Session(b), Session(b)
    th = threading.Thread(target=lambda: report.sql("begin; select count(*) from o4; select pg_sleep(5); commit"))
    th.start()
    while look.sql("select count(*) from pg_locks where relation = 'o4'::regclass") == "0":
        time.sleep(0.05)
    t = time.monotonic()
    s.sql("set lock_timeout = '100ms'; alter table o4 add column memo text")
    took = time.monotonic() - t
    s.sql("insert into o2(id, paid) values (0, true)")
    late = caught_up(look, s)
    print(f"  主要那台　{took:.2f} 秒改完，lock_timeout 沒有觸發")
    print(f"  副本　　　之後 {late:.1f} 秒都停在舊的資料，連另一張表新增的訂單也看不到")
    th.join()
    if took > 1 or late < 2:
        sys.exit("和預期不同：應該是主要那台很快、副本等報表讀完")


if __name__ == "__main__":
    with Lab("ch31") as lab:
        a = lab.primary("max_parallel_maintenance_workers=0", "max_wal_size=4GB", "wal_keep_size=2GB", "autovacuum=off", "max_parallel_workers_per_gather=0")
        s = Session(a)
        print("[PostgreSQL " + s.sql("show server_version").split()[0] + "] 縮小版，關掉了 fsync 與自動清理，秒數只看量級")
        s.sql(f"create table seats(id bigint primary key, session_name text not null, status text not null); insert into seats select g, 'session-' || g % 400, 'free' from generate_series(1, {SEATS}) g; vacuum analyze seats")
        index(a, s)
        s.sql("drop table seats")
        for t, n in (("o1", ORDERS), ("o2", ORDERS), ("o3", ORDERS), ("o4", 1000)):
            s.sql(f"create table {t}(id bigint primary key, paid boolean not null, pay_state text, note text); insert into {t} select g, g % 5 > 0, null, repeat('x', 200) from generate_series(1, {n}) g; vacuum analyze {t}")
        s.sql("checkpoint")
        b = lab.replica(a, "max_standby_streaming_delay=30s", "max_parallel_workers_per_gather=0")
        docker("update", "--cpus", "0.12", b)       # 模擬一台追得很吃力的副本
        fills(a, b, s)
        on_replica(a, b, s)
