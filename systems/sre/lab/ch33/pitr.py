"""真的 PostgreSQL：下午刪錯資料。比較副本、凌晨的備份、還原到刪除前一刻、只救回被刪的那些。"""
import sys
import time

from ch02.text import pad
from ch31.pgbox import Lab, Session, docker

OLD, TODAY, AFTER, CLIENT = 200_000, 3000, 500, 17
ARCHIVE = "mkdir -p /tmp/arch && cp %p /tmp/arch/%f"
ORDERS = "insert into orders(client, amount) select case when g % 40 = 0 then {c} else 100 + g % 60 end, 800 + g % 7 * 100 from generate_series(1, {n}) g"


def sh(box, cmd):
    return docker("exec", "-u", "postgres", box, "sh", "-c", cmd)


def restore(box, name, target):
    """從基礎備份開一座新的資料庫（同一個容器裡的另一個埠），重放到 target 為止。回傳查詢函式與花的秒數。"""
    port, d, t = {"night": 5433, "before": 5434, "late": 5435}[name], f"/tmp/{name}", time.monotonic()
    sh(box, f"cp -r /tmp/base {d} && chmod 700 {d} && touch {d}/recovery.signal && rm -f {d}/postmaster.pid")
    conf = f"restore_command = 'cp /tmp/arch/%f %p'\n{target}\nrecovery_target_action = 'promote'\narchive_mode = off\nport = {port}\n"
    docker("exec", "-i", "-u", "postgres", box, "sh", "-c", f"cat >> {d}/postgresql.auto.conf", input=conf)
    sh(box, f"pg_ctl -D {d} -l {d}/log -w -t 60 start >/dev/null 2>&1 </dev/null")
    ask = lambda q: sh(box, f'psql -X -A -t -p {port} -c "{q}"')
    while ask("select pg_is_in_recovery()") != "f":
        time.sleep(0.1)
    return ask, time.monotonic() - t


def archive_with(s, cmd):
    s.sql(f"alter system set archive_command = '{cmd}'")
    s.sql("select pg_reload_conf()")
    time.sleep(1)                                                 # 等歸檔程序讀到新設定


def broken_archive(box, s):
    """日誌歸檔壞掉時，資料庫自己的統計看得到嗎？兩種壞法都等同一份日誌四秒。"""
    print("[日誌歸檔壞掉] 資料庫自己記的失敗次數，和還沒送出去的日誌")
    out = {}
    for why, cmd in (("目的地滿了（指令回 1）", "false"), ("備份工具不見了（指令回 127）", "backup-tool %p")):
        archive_with(s, cmd)
        s.sql("select pg_stat_reset_shared('archiver')")
        s.sql("insert into orders(client, amount) values (101, 800)")
        s.sql("select pg_switch_wal()")
        time.sleep(4)
        failed = int(s.sql("select failed_count from pg_stat_archiver"))
        waiting = int(sh(box, "ls /var/lib/postgresql/18/docker/pg_wal/archive_status | grep -c ready || true"))
        out[cmd] = (failed > 0, waiting > 0)
        print("  " + pad(why, 32) + pad(f"失敗次數 {failed}", 16) + f"還沒送出去的 {waiting} 份")
    return out


if __name__ == "__main__":
    with Lab("ch33") as lab:
        a = lab.primary("archive_mode=on", "wal_keep_size=1GB", "autovacuum=off")
        b = lab.replica(a, "archive_mode=off")
        s, r = Session(a), Session(b)
        archive_with(s, ARCHIVE)
        s.sql("create table orders(id bigint generated always as identity primary key, client int not null, amount int not null, at timestamptz not null default clock_timestamp())")
        s.sql(ORDERS.format(c=CLIENT, n=OLD))
        sh(a, "pg_basebackup -h 127.0.0.1 -U postgres -D /tmp/base -c fast -X none")                  # 凌晨的備份
        s.sql(ORDERS.format(c=CLIENT, n=TODAY))                                                       # 今天的訂單
        victims = int(s.sql(f"select count(*) from orders where client = {CLIENT}"))
        t_ok = s.sql("select clock_timestamp()")
        time.sleep(0.5)
        gone = int(s.sql(f"with d as (delete from orders where client = {CLIENT} returning 1) select count(*) from d"))
        t = time.monotonic()
        while r.sql(f"select count(*) from orders where client = {CLIENT}") != "0":
            time.sleep(0.01)
        lag = time.monotonic() - t
        time.sleep(0.5)
        t_late = s.sql("select clock_timestamp()")
        s.sql(ORDERS.format(c=101, n=AFTER))                                                          # 刪除之後，別家的客人還在買
        s.sql("select pg_switch_wal()")
        time.sleep(1)
        truth = OLD + TODAY + AFTER
        print(f"[下午 2:20，清理腳本把主辦單位 {CLIENT} 的訂單全刪了] {gone:,} 筆；全部應該有 {truth:,} 筆")
        if gone != victims:
            sys.exit("刪除的筆數和預期不同")
        print(f"  副本上同樣的 {gone:,} 筆　{'不到 1 秒' if lag < 1 else f'{lag:.0f} 秒'}之後也不見了")
        print("  " + pad("做法", 34) + pad("救回被刪的", 14) + pad("今天出事前的新訂單", 22) + "出事後的新訂單")
        base = int(sh(a, "psql -X -A -t -c 'select max(id) from orders'")) - AFTER                       # 出事前最大的編號

        def show(name, ask):
            back = int(ask(f"select count(*) from orders where client = {CLIENT}"))
            today = int(ask(f"select count(*) from orders where id > {OLD} and id <= {base} and client <> {CLIENT}"))
            later = int(ask(f"select count(*) from orders where id > {base}"))
            want = TODAY - TODAY // 40
            print("  " + pad(name, 34) + pad(f"{back:,}/{gone:,}", 14) + pad(f"{today:,}/{want:,}", 22) + f"{later}/{AFTER}")
            return back, today, later
        night, t1 = restore(a, "night", "recovery_target = 'immediate'")
        got = {"night": show("凌晨的備份，整座換回去", night)}
        late, t3 = restore(a, "late", f"recovery_target_time = '{t_late}'")
        got["late"] = show("重放日誌，停在刪除後 0.5 秒", late)
        before, t2 = restore(a, "before", f"recovery_target_time = '{t_ok}'")
        got["before"] = show("重放日誌，停在刪除前 0.5 秒", before)
        # 只搬被刪的那些回正式的資料庫。編號照舊，已經存在的不動
        sh(a, f"psql -X -p 5434 -c \"copy (select * from orders where client = {CLIENT}) to stdout\" > /tmp/rescue.tsv")
        s.sql("create table rescue (like orders)")
        sh(a, "psql -X -q -c '\\copy rescue from /tmp/rescue.tsv'")
        s.sql("insert into orders overriding system value select * from rescue on conflict (id) do nothing")
        got["part"] = show("停在刪除前，只搬被刪的回去", lambda q: s.sql(q))
        total = s.sql("select count(*) from orders")
        print(f"[最後一列的正式資料庫] {int(total):,} 筆，{'等於' if int(total) == truth else '不等於'}應該有的 {truth:,} 筆")
        want = {"night": (OLD // 40, 0, 0), "late": (0, TODAY - TODAY // 40, 0), "before": (gone, TODAY - TODAY // 40, 0), "part": (gone, TODAY - TODAY // 40, AFTER)}
        if got != want or int(total) != truth:
            sys.exit(f"和預期不同：{got}")
        seen = broken_archive(a, s)
        if seen != {"false": (True, True), "backup-tool %p": (False, True)}:
            sys.exit(f"和預期不同：{seen}")
