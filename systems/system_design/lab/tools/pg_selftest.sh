#!/usr/bin/env bash
# 確認真的 PostgreSQL 會表現出 Ch 15、16、24、26 要用的四種行為。沒有 Docker 時以 77 結束。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start -c max_connections=30
T="$(mktemp -d)"; trap 'rm -rf "$T"; pg_stop' EXIT
echo "版本 $(pg_sql 'show server_version')"

pg_sql "create table daily(tenant int, bucket int, n bigint default 0, primary key(tenant,bucket)); insert into daily select 1, b from generate_series(0,15) b"
echo "begin; update daily set n=n+1 where tenant=1 and bucket=0; select pg_sleep(0.005); commit;" > "$T/hot.sql"
echo "\\set b random(0,15)
begin; update daily set n=n+1 where tenant=1 and bucket=:b; select pg_sleep(0.005); commit;" > "$T/spread.sql"
hot=$(pg_bench "$T/hot.sql" -c 8 -j 2 -T 2 | awk '/^tps/{print int($3)}'); spread=$(pg_bench "$T/spread.sql" -c 8 -j 2 -T 2 | awk '/^tps/{print int($3)}')
echo "Ch 15 熱點列：同一列 $hot 次/秒，拆成 16 列 $spread 次/秒"
[ "$spread" -gt $((hot * 2)) ] || { echo "FAIL 拆桶沒有明顯變快"; exit 1; }

pg_sql "create table parcels(id int, tenant int); insert into parcels select g, g%3 from generate_series(1,9) g;
create role app login password 'lab'; grant select on parcels to app; alter table parcels enable row level security;
create policy by_tenant on parcels using (tenant = current_setting('app.tenant', true)::int)"
own=$(pg_sql 'select count(*) from parcels'); none=$(PGUSER_=app pg_sql 'select count(*) from parcels'); one=$(PGUSER_=app pg_sql "set app.tenant=1; select count(*) from parcels")
echo "Ch 16 列級安全：擁有者看到 $own 列，app 沒設租戶看到 $none 列，設為租戶 1 看到 $one 列"
[ "$own/$none/$one" = "9/0/3" ] || { echo "FAIL 預期 9/0/3"; exit 1; }

pg_sql "create table big as select g id, 'x' v from generate_series(1,1000) g"
pg_sql "begin; select count(*) from big; select pg_sleep(3); commit" >/dev/null & long=$!
sleep 0.5; pg_sql "alter table big add column c int" >/dev/null & ddl=$!
sleep 0.5; s=$(date +%s); pg_sql "select count(*) from big" >/dev/null; waited=$(( $(date +%s) - s )); wait $long $ddl
echo "Ch 24 鎖的隊伍：長查詢 3 秒 → 改欄位在等 → 後面的普通讀取也等了約 $waited 秒"
[ "$waited" -ge 1 ] || { echo "FAIL 讀取沒有被擋住"; exit 1; }
if err=$(pg_sql "begin; lock big in access share mode; select pg_sleep(1.5); commit" >/dev/null & sleep 0.4; pg_sql "set lock_timeout='300ms'; alter table big add column d int" 2>&1); then echo "FAIL lock_timeout 沒有生效"; exit 1; else echo "      加上 lock_timeout：$err"; fi

pg_sql "create table outbox(id int primary key, done bool default false); insert into outbox select g from generate_series(1,6) g"
pg_sql "begin; select id from outbox where not done order by id limit 3 for update skip locked; select pg_sleep(1.5); commit" | tr '\n' ' ' > "$T/a" & w=$!
sleep 0.5; b=$(pg_sql "select id from outbox where not done order by id limit 3 for update skip locked" | tr '\n' ' '); wait $w
echo "Ch 26 兩個搬運工同時領件：甲領 $(cat "$T/a")乙領 $b"
[ "$(xargs < "$T/a")/$(echo "$b" | xargs)" = "1 2 3/4 5 6" ] || { echo "FAIL 兩邊領到的不是互斥的兩批"; exit 1; }
echo "PASS pg_selftest"
