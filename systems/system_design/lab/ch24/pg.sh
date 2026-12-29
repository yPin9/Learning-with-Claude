#!/usr/bin/env bash
# 真的 PostgreSQL：鎖的隊伍、哪些改法重寫整張表、無效索引、不停機換成分割表、回填的隱形失敗。沒有容器工具時以 77 結束。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start -c max_connections=40 -c max_wal_size=2GB -c max_parallel_maintenance_workers=0
docker rename "$PGC" "sd-ch24-$$"
T="$(mktemp -d)"; trap 'rm -rf "$T"; pg_stop' EXIT
fail() { echo "FAIL $*"; exit 1; }
want() { [ "$2" = "$3" ] || fail "$1：預期「$3」，得到「$2」"; }
as() { PGUSER_="$1" pg_sql "$2" 2>&1 || true; }
echo "[PostgreSQL $(pg_sql 'show server_version')] 縮小版；fsync 已關閉，時間只看量級"

# 開放式流量：每秒固定送 100 個請求，延遲從「該送出的時間」算起，隊伍才藏不住
traffic() { docker exec -i "$PGC" sh -c "cat > /tmp/$1.sql" < "$T/$1.sql"; docker exec "$PGC" sh -c "rm -f /tmp/$1.log.*; pgbench -n -h 127.0.0.1 -U $2 -f /tmp/$1.sql -c 8 -j 2 -R 100 -T $3 -l --log-prefix=/tmp/$1.log postgres" > "$T/$1.out" 2>&1; }
slow() { docker exec "$PGC" sh -c "cat /tmp/$1.log.*" | awk '{n++; if ($3>m) m=$3; if ($3>500000) s++} END {printf "%d 個請求，最久等 %.2f 秒，超過 0.5 秒的 %d 個", n, m/1e6, s}'; }

echo "[一、鎖的隊伍] 一支報表在讀 parcels（3 秒），第 1 秒有人加一個欄位"
pg_sql "create table parcels(id bigint primary key, tenant_id int not null, tracking_no text, phone text); insert into parcels select g, g%3+1, 'TW'||g, '09'||g from generate_series(1,300000) g"; pg_sql "vacuum analyze parcels"
printf '%s\n' '\set i random(1,300000)' 'select phone from parcels where id=:i;' > "$T/look.sql"
try() {  # 名稱 改欄位的做法
  traffic look postgres 4 & tr=$!; sleep 0.5
  pg_sql "begin; select count(*) from parcels; select pg_sleep(3); commit" >/dev/null & rep=$!
  sleep 1; $2; wait $rep $tr; printf '  %s %s\n' "$1" "$(slow look)"
}
plain() { pg_sql "alter table parcels add column note1 text"; }
ddl() {  # 等不到鎖就放棄，隔一下再來；多句會在同一筆交易裡
  n=0; while [ $n -lt 40 ]; do n=$((n+1)); if e=$(pg_sql "set lock_timeout='100ms'; $1" 2>&1); then return 0; fi
    case "$e" in *"lock timeout"*) sleep 0.4;; *) fail "$e";; esac; done; fail "試了 $n 次都拿不到鎖"; }
polite() { ddl "alter table parcels add column note2 text"; }
try "直接改                     " plain; a=$(slow look | grep -oE '最久等 [0-9]' | grep -oE '[0-9]')
try "lock_timeout 100 毫秒＋重試" polite; echo "    第 $n 次才拿到鎖"; b=$(slow look | grep -oE '最久等 [0-9]' | grep -oE '[0-9]')
[ "$a" -ge 1 ] && [ "$b" = 0 ] && [ "$n" -gt 1 ] || fail "預期直接改要等一秒以上、重試的不用：${a}／${b}／$n"

echo "[二、哪些改法便宜] 30 萬列；看資料檔有沒有換一個（重寫），以及拿的是哪一種鎖"
feed() { docker exec -i "$PGC" psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -d postgres -U "${1:-postgres}"; }
node() { pg_sql "select pg_relation_filenode('parcels')"; }
kind() {  # 名稱 SQL 預期「重寫/掃描/鎖」
  f0=$(node); r=$(printf '%s\n' "begin;" "$2;" "select coalesce((select sum(seq_scan) from pg_stat_xact_user_tables where relname='parcels'),0)||'|'||(select string_agg(distinct mode, ',') from pg_locks where relation='parcels'::regclass and pid=pg_backend_pid() and mode ~ '^(AccessEx|ShareUp|ShareL)');" "commit;" | feed)
  w=沒有; [ "$(node)" = "$f0" ] || w=重寫; c=沒有; [ "${r%%|*}" = 0 ] || c=掃過; [ "$w" = 重寫 ] && c=掃過
  case "$r" in *AccessExclusive*) l=連讀都擋;; *ShareUpdate*) l=不擋讀寫;; *) l=擋寫入;; esac
  printf '  %s  %s  %s  %s\n' "$1" "$w" "$c" "$l"; want "$1" "$w/$c/$l" "$3"
}
echo "  做法                                    重寫  掃描  拿著的鎖"
kind "加欄位，固定的預設值                  " "alter table parcels add column m date not null default '2027-02-01'" "沒有/沒有/連讀都擋"
kind "加欄位，每列不同的預設值（亂數）      " "alter table parcels add column r float default random()" "重寫/掃過/連讀都擋"
kind "改型別 int → bigint                   " "alter table parcels alter column tenant_id type bigint" "重寫/掃過/連讀都擋"
kind "刪欄位                                " "alter table parcels drop column r" "沒有/沒有/連讀都擋"
kind "加檢查條件，一次做完                  " "alter table parcels add constraint c1 check (m < '2027-03-01')" "沒有/掃過/連讀都擋"
kind "加檢查條件，先不驗（NOT VALID）       " "alter table parcels add constraint c2 check (m < '2027-03-01') not valid" "沒有/沒有/連讀都擋"
kind "再驗（VALIDATE）                      " "alter table parcels validate constraint c2" "沒有/掃過/不擋讀寫"
kind "建索引（沒有 CONCURRENTLY）           " "create index p1 on parcels(tenant_id)" "沒有/掃過/擋寫入"

cat > "$T/load.sql" <<'S'
drop table parcels;
create role app login; create role mover login bypassrls; grant create on schema public to mover;
create table parcels(id bigint primary key, tenant_id int not null, status text);
insert into parcels select g, g%3+1, 'loaded' from generate_series(1,50000) g;
create sequence events_id;
create table events(id bigint primary key default nextval('events_id'), parcel_id bigint not null, tenant_id int not null, status text not null, occurred_at timestamptz not null, received_at timestamptz not null default now(), location text not null, raw text);
insert into events(parcel_id, tenant_id, status, occurred_at, location) select p, p%3+1, 'status'||s, timestamptz '2026-12-01'+p*interval '7 seconds'+s*interval '5 hours', '站'||lpad((p*s%120)::text,3,'0') from generate_series(1,8) s, generate_series(1,50000) p;
create index events_parcel on events(parcel_id); create index events_tenant on events(tenant_id);
insert into events(parcel_id, tenant_id, status, occurred_at, location) select parcel_id, tenant_id, status, occurred_at, location from events where id%1000=7;
alter table events enable row level security; alter table events force row level security;
create policy by_tenant on events to app using (tenant_id = current_setting('app.tenant')::int);
grant select, insert on events to app; grant usage on sequence events_id to app, mover; grant select, insert, update, delete on events, parcels to mover; grant select on parcels to app;
vacuum analyze events; vacuum analyze parcels;
S
pg_file "$T/load.sql"
cat > "$T/app.sql" <<'S'
\set p random(1,50000)
\set t :p % 3 + 1
\set s random(1,2000000000)
begin;
select set_config('app.tenant', :t::text, true);
select status, occurred_at, location from events where parcel_id=:p order by occurred_at;
insert into events(parcel_id,tenant_id,status,occurred_at,location) values(:p,:t,'line_haul',timestamptz '2027-01-10'+:s*interval '1 millisecond','站001');
commit;
S
echo "[三、不停機換成分割表] 40 萬筆事件"
naive=$(printf '%s\n' "begin;" "alter table events add column parcel_month date not null default '2027-02-01';" "alter table events rename to old;" "create table events (like old including defaults) partition by range (parcel_month);" \
  "alter table events attach partition old for values from (minvalue) to ('2027-03-01');" "grant select on events to app;" "set role app;" "select set_config('app.tenant','1',true);" "select count(distinct tenant_id) from events;" "rollback;" | feed | tail -1)
step() { printf '  %s %s\n' "$1" "$2"; }
step "0 彩排，故意忘了重建列級安全，再收回   " "店 1 看得到 $naive 家店的事件"; want "忘了政策" "$naive" "3"
echo "  （舊程式開始讀寫，每秒 100 次；另有一支 1.5 秒的報表每隔 1 秒跑一次）"
n0=$(pg_sql "select count(*) from events")
traffic app app 17 & tr=$!; sleep 1
( while [ ! -e "$T/stop" ]; do pg_sql "begin; select count(*) from events; select pg_sleep(1.5); commit" >/dev/null 2>&1 || true; sleep 1; done ) & rep=$!; t0=$(date +%s)
try_ddl() { ddl "$2"; step "$1" "試 $n 次"; }
try_ddl "1 兩張表加月份欄，預設 2027-02-01      " "alter table parcels add column parcel_month date not null default '2027-02-01'; alter table events add column parcel_month date not null default '2027-02-01'"
H="(parcel_id, occurred_at, status, parcel_month) include (location, tenant_id)"
if e=$(pg_sql "create unique index concurrently events_old_history on events $H" 2>&1); then fail "有重複資料卻建得起唯一索引"; fi
step "2 建唯一索引                           " "失敗：$(echo "$e" | head -1 | grep -oE 'could not create.*')"
bad=$(pg_sql "select relname||'，'||pg_size_pretty(pg_relation_size(oid)) from pg_class join pg_index on indexrelid=oid where not indisvalid"); step "  留下一個無效的索引                   " "$bad"
[ -n "$bad" ] || fail "預期留下無效索引"
pg_sql "create unique index concurrently if not exists events_old_history on events $H" 2>/dev/null; v=$(pg_sql "select case when indisvalid then '有效' else '仍然無效' end from pg_index where indexrelid='events_old_history'::regclass"); step "  加上 IF NOT EXISTS 再跑一次          " "回報成功，索引$v"; want "IF NOT EXISTS" "$v" "仍然無效"
pg_sql "drop index concurrently events_old_history"
d=$(as mover "create table events_dup (like events); with d as (select id, row_number() over (partition by parcel_id, occurred_at, status order by id) k from events), x as (delete from events e using d where e.id=d.id and d.k>1 returning e.*), y as (insert into events_dup select * from x returning 1) select count(*) from y"); step "3 重複的事件搬到旁邊，每組留最早那筆   " "$d 筆"; want "重複" "$d" "400"
pg_sql "create unique index concurrently events_old_history on events $H"; pg_sql "create index concurrently events_old_report on events(tenant_id, status, occurred_at) include (parcel_id, parcel_month)"; pg_sql "create unique index concurrently events_old_changes on events(tenant_id, id, parcel_month)"
want "無效索引" "$(pg_sql "select count(*) from pg_index where not indisvalid")" "0"; step "4 三個新索引                           " "一次一個，都有效"
try_ddl "5 月份的檢查條件，先不驗，再驗         " "alter table events add constraint until_feb check (parcel_month < '2027-03-01') not valid"; pg_sql "alter table events validate constraint until_feb"
swap="alter table events rename to events_until_2027_02;
create table events (like events_until_2027_02 including defaults) partition by range (parcel_month);
create unique index events_history on events $H; create index events_report on events(tenant_id, status, occurred_at) include (parcel_id, parcel_month); create unique index events_changes on events(tenant_id, id, parcel_month);
alter table events attach partition events_until_2027_02 for values from (minvalue) to ('2027-03-01');
create table events_2027_03 partition of events for values from ('2027-03-01') to ('2027-04-01'); create table events_2027_04 partition of events for values from ('2027-04-01') to ('2027-05-01'); create table events_2027_05 partition of events for values from ('2027-05-01') to ('2027-06-01')"
guard="alter table events enable row level security; alter table events force row level security; create policy by_tenant on events to app using (tenant_id = current_setting('app.tenant')::int); grant select, insert on events to app; revoke all on events_until_2027_02 from app; grant select, insert, update, delete on events to mover"
try_ddl "6 換表：改名、建空殼、掛上去、補權限   " "$swap; $guard"
[ $(( $(date +%s) - t0 )) -lt 16 ] || fail "流量停了才換完表，這次不算"; touch "$T/stop"; wait $rep; wait $tr || true
err=$(grep -cE 'ERROR|aborted' "$T/app.out" || true); step "全程的舊程式流量                       " "$(slow app)，錯誤 $err 個"; want "錯誤" "$err" "0"
sent=$(docker exec "$PGC" sh -c 'cat /tmp/app.log.*' | wc -l | xargs); n1=$(pg_sql "select count(*) from events"); step "對帳：原有 − 重複 ＋ 新寫 ＝ 現在      " "$n0 − $d ＋ $sent ＝ $n1"; want "對帳" "$((n0 - d + sent))" "$n1"
want "舊程式寫到舊的那一份" "$(pg_sql "select count(*) from events_until_2027_02")" "$n1"
back=$(printf '%s\n' "begin;" "alter table events detach partition events_until_2027_02;" "alter table events rename to events_shell;" "alter table events_until_2027_02 rename to events;" "grant select, insert on events to app;" "set role app;" "select set_config('app.tenant','1',true);" \
  "insert into events(parcel_id,tenant_id,status,occurred_at,location) values(3,1,'loaded','2027-02-20','站001');" "select count(distinct tenant_id) from events;" "rollback;" | feed | tail -1); step "退路演練（最後收回）：換回舊表         " "店 1 讀得到、寫得進，看到 $back 家店"; want "退路" "$back" "1"
ins() { as app "begin; set local app.tenant='1'; insert into events(parcel_id,tenant_id,status,occurred_at,location$1) values(60000,1,'loaded','2027-03-02 10:00+08','站001'$2) on conflict do nothing; commit" | head -1; }
ins ", parcel_month" ",'2027-03-01'"; ins ", parcel_month" ",'2027-03-01'"; m3=$(pg_sql "select count(*) from events_2027_03"); step "新程式寫三月的包裹，同一筆事件送兩次   " "三月那一份有 $m3 筆"; want "唯一鍵" "$m3" "1"
ins "" ""; old=$(pg_sql "select count(*) from events_until_2027_02 where parcel_id=60000"); step "舊程式也來寫同一件，沒帶月份           " "沒有錯誤，$old 筆進了舊的那一份"; want "安靜地放錯" "$old" "1"
try_ddl "7 收縮：拿掉預設值                     " "alter table events alter column parcel_month drop default; alter table parcels alter column parcel_month drop default"
x=$(ins "" ""); step "  舊程式再寫一次                       " "$(echo "$x" | cut -c1-72)"; case "$x" in ERROR*) ;; *) fail "拿掉預設值後，舊程式應該報錯";; esac

echo "[四、索引總帳] 每筆事件佔幾 bytes，乘上 9.4 億筆"
pg_sql "select relname, round(pg_relation_size(oid)/$n1.0) from pg_class where relkind='i' and relname in ('events_pkey','events_parcel','events_tenant','events_old_history','events_old_report','events_old_changes') order by array_position(array['events_pkey','events_parcel','events_tenant','events_old_history','events_old_report','events_old_changes'], relname::text)" | awk -F'|' '
  {b[$1]=$2; printf "  %-20s %3d bytes  %4.0f GB\n", $1, $2, $2*0.94} END {o=b["events_pkey"]+b["events_parcel"]+b["events_tenant"]; n=b["events_old_history"]+b["events_old_report"]+b["events_old_changes"];
  printf "  換之前三個 %d bytes（%.0f GB）→ 並存六個 %d（%.0f GB）→ 清理後三個 %d（%.0f GB）\n", o, o*.94, o+n, (o+n)*.94, n, n*.94}'
cat > "$T/more.sql" <<'S'
select format('create table events_%s partition of events for values from (%L) to (%L)', to_char(m,'YYYY_MM'), m::date, (m+interval '1 month')::date) from generate_series('2027-06-01'::date, '2029-01-01', interval '1 month') m \gexec
insert into events(parcel_id, tenant_id, status, occurred_at, location, parcel_month) select 100000+k*1000+p, p%3+1, 'status'||s, m+p*interval '30 minutes'+s*interval '5 hours', '站001', m from generate_series(0,22) k, lateral (select ('2027-03-01'::date+k*interval '1 month')::date m) x, generate_series(1,1000) p, generate_series(1,8) s;
insert into events(parcel_id, tenant_id, status, occurred_at, location, parcel_month) select p, p%3+1, 'returned', '2029-01-20', '站009', '2027-02-01' from generate_series(1,30) p;
S
pg_file "$T/more.sql"; pg_sql "vacuum analyze events"
from=$(pg_sql "select max(id)-60 from events where tenant_id=1")
feed_q() {  # 名稱 多的條件
  q="select id, parcel_id, status, occurred_at from events where tenant_id=1 and id>$from $2 order by id limit 500"; pg_sql "$q; explain (analyze, buffers, costs off, timing off, summary off) $q" > "$T/p"
  k=$(grep -cE 'Scan.* on events_[0-9a-z_]+ ' "$T/p" || true); buf=$(grep -oE 'shared hit=[0-9]+( read=[0-9]+)?' "$T/p" | head -1 | grep -oE '[0-9]+' | awk '{x+=$1} END{print x}'); got=$(pg_sql "select count(*) from ($q) z")
  printf '  %s 翻 %2d 份，碰 %3d 頁，拿到 %s 筆\n' "$1" "$k" "$buf" "$got"; }
echo "[變更清單 $(pg_sql "select count(*) from pg_inherits where inhparent='events'::regclass") 份分割] 店 1 問最新的 60 個編號裡，有哪些是自己的"
feed_q "不帶月份            " ""; g0=$got; feed_q "只看最近三個月建的單" "and parcel_month >= '2028-11-01'"; g1=$got
[ "$g0" -gt "$g1" ] || fail "預期帶月份會漏：${g0}／$g1"

echo "[五、回填] parcels 30 萬件，補一個新欄位；同時每秒有 100 次正常的更新"
pg_sql "drop table parcels cascade; create role keeper; create table parcels(id bigint primary key, tenant_id int not null, status text, closed_at timestamptz); insert into parcels select g, g%3+1, 'delivered' from generate_series(1,300000) g;
alter table parcels owner to keeper; alter table parcels enable row level security; alter table parcels force row level security; create policy by_tenant on parcels to app using (tenant_id = current_setting('app.tenant')::int); grant select, update on parcels to mover"
set_="update parcels set closed_at=timestamptz '2026-12-20' where closed_at is null"
r=$(printf '%s\n' "set role keeper;" "with u as ($set_ returning 1) select count(*) from u;" | feed && echo "結束碼 0" ); echo "  表的擁有者來跑：改到 $(echo $r | sed 's/ /  件，/')"; want "擁有者" "$(echo "$r" | head -1)" "0"
printf '%s\n' '\set i random(1,300000)' "update parcels set status='x' where id=:i;" > "$T/upd.sql"
mb() { pg_sql "select pg_size_pretty(pg_relation_size('parcels'))"; }
big() { as mover "$set_" >/dev/null; }
small() { for ((k=0; k<300000; k+=5000)); do echo "update parcels set closed_at=timestamptz '2026-12-20' where id>$k and id<=$((k+5000)) and closed_at is null; select pg_sleep(0.02);"; done | feed mover >/dev/null; }
for way in big small; do
  pg_sql "update parcels set closed_at=null"; pg_sql "vacuum full parcels"; m0=$(mb)
  traffic upd postgres 3 & tr=$!; sleep 0.7; $way; wait $tr; left=$(pg_sql "select count(*) from parcels where closed_at is null"); want "回填後還空著" "$left" "0"
  [ $way = big ] && nm="一句改完 30 萬件    " || nm="60 批，每批 5,000 件"; printf '  %s %s；表 %s → %s\n' "$nm" "$(slow upd)" "$m0" "$(mb)"
done
echo "PASS ch24/pg.sh"
