#!/usr/bin/env bash
# 真的 PostgreSQL：多個搬運工、順序顛倒、在同一個資料庫裡搬家、變更清單的漏洞。沒有容器工具時以 77 結束。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start -c max_connections=40 -c max_wal_size=2GB
docker rename "$PGC" "sd-ch26-$$"
T="$(mktemp -d)"; trap 'rm -rf "$T"; pg_stop' EXIT
fail() { echo "FAIL $*"; exit 1; }
want() { [ "$2" = "$3" ] || fail "$1：預期「$3」，得到「$2」"; }
feed() { docker exec -i "$PGC" psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -d postgres -U postgres; }
run() { docker exec -i "$PGC" sh -c "cat > /tmp/$1.sql" < "$T/$1.sql"; docker exec "$PGC" pgbench -n -h 127.0.0.1 -U postgres -f "/tmp/$1.sql" "${@:2}" postgres > "$T/$1.out" 2>&1; }
echo "[PostgreSQL $(pg_sql 'show server_version')] 縮小版；fsync 已關閉，次數只能比倍數"

echo "[一、三個搬運工搶同一張待搬清單] 每批 20 則、做 10 毫秒，跑 2 秒"
pg_sql "create table outbox(id int primary key, done bool not null default false); create index waiting on outbox(id) where not done; create table dest(id int)"
move() {  # 名稱 鎖的寫法
  pg_sql "truncate outbox, dest; insert into outbox select g from generate_series(1,40000) g"; pg_sql "vacuum analyze outbox"
  printf '%s\n' "begin;" "with b as (select id from outbox where not done order by id limit 20 $2), d as (update outbox o set done=true from b where o.id=b.id) insert into dest select id from b;" "select pg_sleep(0.01);" "commit;" > "$T/mv.sql"
  run mv -c 3 -j 1 -T 2; r=$(pg_sql "select count(distinct id)||'|'||count(*)-count(distinct id) from dest"); printf '  %s 搬了 %5d 則，重複 %d 則\n' "$1" "${r%|*}" "${r#*|}"; got=${r%|*}; dup=${r#*|}
}
move "不鎖                        " ""; [ "$dup" -gt 0 ] || fail "不鎖應該會重複"
move "FOR UPDATE                  " "for update"; slow=$got; want "FOR UPDATE 重複" "$dup" "0"
move "FOR UPDATE SKIP LOCKED      " "for update skip locked"; want "SKIP LOCKED 重複" "$dup" "0"; [ "$got" -gt $((slow * 3 / 2)) ] || fail "SKIP LOCKED 沒有明顯比較快：$slow → $got"
b=$(pg_sql "select count(*) from outbox where done"); printf '%s\n' "set application_name='victim';" "begin;" "with b as (select id from outbox where not done order by id limit 20 for update skip locked), d as (update outbox o set done=true from b where o.id=b.id) insert into dest select id from b;" "select pg_sleep(5);" "commit;" | feed >/dev/null 2>&1 & v=$!
sleep 0.6; h=$(pg_sql "select count(*) from (select 1 from outbox where not done and id not in (select id from outbox where not done for update skip locked)) z"); k=$(pg_sql "select count(pg_terminate_backend(pid)) from pg_stat_activity where application_name='victim'"); wait $v || true; want "被砍掉的搬運工手上有幾則" "$h/$k" "20/1"
a=$(pg_sql "select count(*) from outbox where done"); echo "  其中一個領了 20 則、做到一半被砍掉：清單上「已搬」從 $b 變成 ${a}，那 20 則自動放回"; want "放回" "$a" "$b"

echo "[二、同一件包裹的五次改動，被四個搬運工分走] 1,000 件"
apply() {  # 名稱 覆蓋的條件
  pg_sql "drop table if exists outbox, dest; create table outbox(id int primary key, parcel int, ver int, done bool not null default false); create index waiting on outbox(id) where not done; insert into outbox select (v-1)+(p-1)*5+1, p, v from generate_series(1,1000) p, generate_series(1,5) v; create table dest(parcel int primary key, ver int)"; pg_sql "vacuum analyze outbox"
  printf '%s\n' "\\set nap random(0,6)" "begin;" "with b as (select id from outbox where not done order by id limit 1 for update skip locked), d as (update outbox o set done=true from b where o.id=b.id returning o.parcel, o.ver, pg_sleep(:nap/1000.0)) insert into dest select parcel, ver from d on conflict (parcel) do update set ver=excluded.ver $2;" "commit;" > "$T/ap.sql"
  run ap -c 4 -j 2 -t 1300; left=$(pg_sql "select count(*) from outbox where not done"); want "搬完" "$left" "0"; stale=$(pg_sql "select count(*) from dest where ver<>5"); printf '  %s 停在舊狀態的 %3d 件\n' "$1" "$stale"
}
apply "後到的直接蓋                " ""; [ "$stale" -gt 0 ] || fail "預期會有舊狀態蓋掉新狀態"
apply "只有版本較新才蓋（WHERE）   " "where excluded.ver > dest.ver"; want "版本條件" "$stale" "0"

echo "[三、在同一個資料庫裡，把舊的那一份搬到瘦的表] 10 萬筆，每筆帶 1,200 bytes 原始訊息；同時每秒約 1,000 次改動或刪除"
cat > "$T/load.sql" <<'S'
create table events(id bigint not null, parcel_id bigint not null, tenant_id int not null, status text not null, occurred_at timestamptz not null, location text not null, parcel_month date not null, raw text, raw_ref text) partition by range(parcel_month);
create table events_fat partition of events for values from (minvalue) to ('2027-03-01'); create table events_2027_03 partition of events for values from ('2027-03-01') to ('2027-04-01');
create unique index events_history on events(parcel_id, occurred_at, status, parcel_month) include(location, tenant_id); create unique index events_changes on events(tenant_id, id, parcel_month);
create table seed as select g id, g/8 parcel_id, g%3+1 tenant_id, 'status'||g%8 status, timestamptz '2026-12-01'+g*interval '1 minute' occurred_at, '站'||lpad((g%120)::text,3,'0') as location, date '2027-02-01' parcel_month, repeat(md5(g::text), 37) raw, 'pack/'||g/5000||'#'||g%5000 raw_ref from generate_series(1,100000) g;
create function same() returns trigger language plpgsql as $$ begin
  if tg_op='DELETE' then delete from events_thin where id=old.id; return old; end if;
  insert into events_thin values(new.id,new.parcel_id,new.tenant_id,new.status,new.occurred_at,new.location,new.parcel_month,null,new.raw_ref) on conflict(id) do update set location=excluded.location, status=excluded.status;
  return new; end $$;
S
pg_file "$T/load.sql"
printf '%s\n' '\set i random(1,100000)' '\set d random(1,4)' '\if :d <= 2' 'delete from events where id=:i and parcel_month='"'2027-02-01'"';' '\else' "update events set location='站'||:d where id=:i and parcel_month='2027-02-01';" '\endif' > "$T/live.sql"
cat > "$T/cmp.sql" <<'S'
with s as (select id/1000 seg, md5(string_agg(concat_ws(',',id,parcel_id,tenant_id,status,occurred_at,location,raw_ref),'|' order by id)) x from events_fat group by 1), t as (select id/1000 seg, md5(string_agg(concat_ws(',',id,parcel_id,tenant_id,status,occurred_at,location,raw_ref),'|' order by id)) x from events_thin group by 1)
select count(*)||'|'||count(*) filter (where s.x is distinct from t.x)||'|'||(select count(*) from events_thin n where not exists(select 1 from events_fat o where o.id=n.id))||'|'||(select count(*) from events_fat)||'|'||(select count(*) from events_thin) from s full join t using(seg);
S
copy_() {  # 名稱 讀的時候加的鎖
  pg_sql "set client_min_messages=warning; drop trigger if exists same on events_fat; drop table if exists events_thin; truncate events; insert into events(id,parcel_id,tenant_id,status,occurred_at,location,parcel_month,raw,raw_ref) select id,parcel_id,tenant_id,status,occurred_at,location,parcel_month,raw,raw_ref from seed; create index if not exists fat_id on events_fat(id); create table events_thin(like events_fat, primary key(id)); create or replace trigger same after insert or update or delete on events_fat for each row execute function same()"; pg_sql "analyze events"
  run live -c 4 -j 2 -R 1000 -T 4 & lv=$!; sleep 0.5
  for ((k=0; k<100000; k+=5000)); do echo "with b as materialized (select * from events_fat where id>$k and id<=$((k+5000)) $2), w as (select pg_sleep(0.05)) insert into events_thin select id,parcel_id,tenant_id,status,occurred_at,location,parcel_month,null,raw_ref from b, w on conflict do nothing;"; done | feed
  wait $lv; IFS='|' read -r segs bad ghost n1 n2 <<< "$(pg_file "$T/cmp.sql")"; [ "$segs" -gt 90 ] || fail "只比了 $segs 段"
  printf '  %s 比 %d 段，%2d 段不同；刪掉的又出現 %d 筆；舊 %d 筆、新 %d 筆\n' "$1" "$segs" "$bad" "$ghost" "$n1" "$n2"
}
copy_ "觸發器同步＋回填沒有鎖來源  " ""; [ "$ghost" -gt 0 ] || fail "預期刪掉的會回來"
copy_ "觸發器同步＋回填 FOR SHARE  " "for share"; want "鎖住來源之後" "$bad/$ghost" "0/0"
sz() { pg_sql "select pg_size_pretty(pg_total_relation_size('$1'))"; }
pg_sql "create unique index concurrently thin_history on events_thin(parcel_id, occurred_at, status, parcel_month) include(location, tenant_id)"; pg_sql "create unique index concurrently thin_changes on events_thin(tenant_id, id, parcel_month)"
pg_sql "alter table events_thin add constraint feb check(parcel_month < '2027-03-01') not valid"; pg_sql "alter table events_thin validate constraint feb"; f=$(sz events_fat); t=$(sz events_thin)
pg_sql "begin; set local lock_timeout='200ms'; drop trigger same on events_fat; alter table events detach partition events_fat; alter table events attach partition events_thin for values from (minvalue) to ('2027-03-01'); commit"
want "切換後筆數" "$(pg_sql "select count(*) from events")" "$n1"; echo "  切換：一筆交易換掉分割，$n1 筆都在；這一份 $f → ${t}。舊的先留著，還沒刪"

echo "[四、變更清單] 工作者甲拿到編號 1、還沒提交；乙拿到 2、已提交；讀的人這時來問"
pg_sql "create table changes(id bigserial primary key, what text)"; f0=$(pg_sql "select pg_relation_filenode('changes')"); pg_sql "insert into changes(what) select 'x' from generate_series(1,5); alter table changes add column tx xid8 not null default pg_current_xact_id()"; want "加 tx 欄不重寫" "$(pg_sql "select pg_relation_filenode('changes')")" "$f0"; pg_sql "truncate changes restart identity"
safe="and tx < pg_snapshot_xmin(pg_current_snapshot())"; ask() { pg_sql "select coalesce(string_agg(id::text, '、' order by id), '沒有') from changes where id>$1 $2"; }
pg_sql "begin; insert into changes(what) values('甲'); select pg_sleep(1.5); commit" >/dev/null & w=$!; sleep 0.5; pg_sql "insert into changes(what) values('乙')"
n1=$(ask 0 ""); s1=$(ask 0 "$safe"); wait $w; n2=$(ask 2 ""); s2=$(ask 0 "$safe")
echo "  只看編號              第一次拿到 ${n1}，第二次（從 2 之後問）拿到 $n2 → 編號 1 永遠漏掉"; echo "  只給比最舊交易更早的  第一次拿到 ${s1}，第二次拿到 $s2"; want "變更清單" "$n1/$n2/$s1/$s2" "2/沒有/沒有/1、2"
pg_sql "create table other(i int); begin; insert into other values(1); select pg_sleep(1.2); commit" >/dev/null & w=$!; sleep 0.4; pg_sql "insert into changes(what) values('丙')"; x=$(ask 2 "$safe"); wait $w
pg_sql "begin; select count(*) from other; select pg_sleep(1.2); commit" >/dev/null & w=$!; sleep 0.4; y=$(ask 2 "$safe"); wait $w
echo "  別張表上有一筆長交易在寫：拿到 ${x}；只是在讀的長交易：拿到 $y"; want "長交易" "$x/$y" "沒有/3"
echo "PASS ch26/pg.sh"
