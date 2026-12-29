#!/usr/bin/env bash
# 真的 PostgreSQL：忘了寫條件、誰會繞過列級安全、連線重用、檢視表、體檢。沒有容器工具時以 77 結束。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start -c max_connections=30
T="$(mktemp -d)"; trap 'rm -rf "$T"; pg_stop' EXIT
fail() { echo "FAIL $*"; exit 1; }
want() { [ "$2" = "$3" ] || fail "$1：預期「$3」，得到「$2」"; }
own() { PGUSER_=owner pg_sql "$1" 2>&1 || true; }
app() { PGUSER_=app pg_sql "$1" 2>&1 || true; }
# 一條連線依序跑好幾個請求，出錯也繼續，就像連線池把同一條連線借給不同的人
conn() { printf '%s\n' "$1" | docker exec -i "$PGC" psql -X -q -A -t -h 127.0.0.1 -d postgres -U app 2>&1; }
echo "[PostgreSQL $(pg_sql 'show server_version')] 三家店、各 1,000 件包裹"
pg_sql "create role owner login password 'lab'; create role app login password 'lab'; grant create on schema public to owner"
own "create table parcels(id int primary key, tenant_id int not null, tracking_no text unique, status text);
insert into parcels select g, g%3+1, 'TW'||lpad(g::text,9,'0'), 'loaded' from generate_series(1,3000) g;
create index parcels_tenant on parcels(tenant_id, id); grant select, insert, update on parcels to app"

echo "[忘了寫條件] 店 1 的後台查包裹，工程師漏了 WHERE tenant_id"
a=$(app "select count(*) from parcels"); echo "  沒有列級安全            看到 $a 件"
own "alter table parcels enable row level security; create policy by_tenant on parcels using (tenant_id = current_setting('app.tenant')::int)"
b=$(app "begin; set local app.tenant='1'; select count(*) from parcels; commit"); echo "  有列級安全              看到 $b 件"
c=$(app "begin; set local app.tenant='1'; insert into parcels values(9001, 2, 'TW9001', 'loaded'); commit"); echo "  替店 2 寫一筆            $c"
want "忘了條件" "$a/$b" "3000/1000"; case "$c" in *"violates row-level security"*) ;; *) fail "寫得進別家的資料";; esac

echo "[誰不受約束] 都沒有設定租戶"
o=$(own "select count(*) from parcels"); echo "  表的擁有者              看到 $o 件"
own "alter table parcels force row level security"; f=$(own "select count(*) from parcels"); echo "  擁有者，加上 FORCE      $f"
s=$(pg_sql "select count(*) from parcels"); echo "  超級使用者，加上 FORCE  看到 $s 件"
want "擁有者" "$o/$s" "3000/3000"; case "$f" in *ERROR*) ;; *) fail "FORCE 沒有生效";; esac

echo "[連線重用] 同一條連線：請求甲是店 1，請求乙忘了設定租戶"
x=$(conn "set app.tenant='1'; select count(*) from parcels;
select count(*) from parcels;" | tail -1); echo "  甲用 SET                乙看到 $x 件，全是店 1 的"
y=$(conn "begin; set local app.tenant='1'; select count(*) from parcels; commit;
select count(*) from parcels;" | tail -1); echo "  甲用 SET LOCAL          乙：$y"
want "SET 殘留" "$x" "1000"; case "$y" in *ERROR*) ;; *) fail "SET LOCAL 之後乙應該出錯";; esac

echo "[沒設定時會怎樣] 三種政策寫法；全新的連線 vs 有人用過 SET LOCAL 的連線"
try() {  # 名稱 政策運算式 預期（新／舊）
  own "alter policy by_tenant on parcels using (tenant_id = $2)"
  n=$(conn "select count(*) from parcels;" | tail -1); u=$(conn "begin; set local app.tenant='1'; commit; select count(*) from parcels;" | tail -1)
  k() { case "$1" in *unrecognized*) echo "錯誤：沒有這個設定";; *"invalid input"*) echo "錯誤：空字串不是整數";; *) echo "$1 列";; esac; }
  printf '  %s  全新：%s；用過：%s\n' "$1" "$(k "$n")" "$(k "$u")"; want "$1" "$(k "$n")/$(k "$u")" "$3"
}
try "current_setting(…, true)        " "current_setting('app.tenant', true)::int" "0 列/錯誤：空字串不是整數"
try "nullif(current_setting(…, true))" "nullif(current_setting('app.tenant', true), '')::int" "0 列/0 列"
try "current_setting(…)              " "current_setting('app.tenant')::int" "錯誤：沒有這個設定/錯誤：空字串不是整數"
for r in "commit" "rollback" "commit; reset app.tenant" "commit; discard all"; do
  z=$(conn "begin; set local app.tenant='1'; $r; select coalesce('「'||current_setting('app.tenant', true)||'」', 'NULL');" | tail -1); echo "    $r 之後的值是 $z"; want "$r" "$z" "「」"; done

echo "[Ch 15 的檢視表] 擁有者建了一個統計用的檢視表給 app 讀；店 1 去查"
own "alter table parcels no force row level security; create view per_shop as select tenant_id, count(*) n from parcels group by 1; grant select on per_shop to app"
v1=$(app "begin; set local app.tenant='1'; select count(*) from per_shop; commit"); own "alter view per_shop set (security_invoker = true)"
v2=$(app "begin; set local app.tenant='1'; select count(*) from per_shop; commit"); echo "  預設                    看到 $v1 家店的數字"; echo "  security_invoker=true   看到 $v2 家店的數字"; want "檢視表" "$v1/$v2" "3/1"

echo "[合法的跨租戶] 收件人只有單號，還不知道是哪家店"
own "alter policy by_tenant on parcels to app; create policy lookup_only on parcels for select to owner using (true);
create function find_parcel(t text) returns table(tenant_id int, id int) language sql stable security definer set search_path = pg_catalog, public as 'select tenant_id, id from public.parcels where tracking_no = t';
revoke all on function find_parcel(text) from public; grant execute on function find_parcel(text) to app; alter table parcels force row level security"
w=$(app "select * from find_parcel('TW000000777')"); echo "  find_parcel 回傳店與編號：${w}；之後照樣設定租戶再查"; want "查詢函式" "$w" "1|777"
u0=$(own "with u as (update parcels set status='delivered' returning 1) select count(*) from u"); echo "  這時擁有者跑一支回填腳本，想改 3000 件：改到 $u0 件，沒有錯誤"; want "擁有者回填" "$u0" "0"

echo "[速度] 用主鍵拿一件；有政策的 app 與不受約束的超級使用者輪流跑，各 3 次、每次 1 秒"
echo "\\set i random(1,1000)*3
begin; select set_config('app.tenant','1',true); select status from parcels where id=:i; commit;" > "$T/rls.sql"
docker exec -i "$PGC" sh -c 'cat > /tmp/b.sql' < "$T/rls.sql"
tps() { docker exec "$PGC" pgbench -n -h 127.0.0.1 -U "$1" -f /tmp/b.sql -c 4 -j 2 -T 1 postgres | awk '/^tps/{print int($3)}'; }
for _ in 1 2 3; do r1=$(tps app); r0=$(tps postgres); echo "$r1 $r0"; done | awk '{printf "  有政策 %d 次/秒，沒有 %d 次/秒，%.2f 倍\n", $1, $2, $1/$2}'
pg_sql "analyze parcels"
plan=$(app "begin; set local app.tenant='1'; explain (costs off) select status from parcels order by id limit 50; commit"); echo "$plan" | grep -E 'Index' | sed 's/^/  /'
echo "$plan" | grep -q "Index Cond: (tenant_id" || fail "政策沒有用到租戶索引"

echo "[體檢] 每一張有 tenant_id 的表，都要開啟並強制；分割出來的每一份，app 不能直接讀"
own "create table events(tenant_id int, parcel_month date) partition by range(parcel_month); create table events_2026_12 partition of events for values from ('2026-12-01') to ('2027-01-01');
insert into events select g%3+1, '2026-12-01' from generate_series(1,30) g; alter table events enable row level security; alter table events force row level security;
create policy by_tenant on events to app using (tenant_id = current_setting('app.tenant')::int); grant select on events to app"
check() { pg_sql "select c.relname || '：' || case when relispartition then 'app 可以繞過上層直接讀' when not relrowsecurity then '沒有開啟' when not relforcerowsecurity then '擁有者會繞過' else '沒有政策' end
  from pg_class c join pg_attribute a on a.attrelid=c.oid and a.attname='tenant_id' where c.relkind in ('r','p') and c.relnamespace='public'::regnamespace
  and case when relispartition then has_table_privilege('app', c.oid, 'select') else not relrowsecurity or not relforcerowsecurity or not exists(select 1 from pg_policy where polrelid=c.oid) end order by 1"; }
seen=$(pg_sql "select count(*) from pg_attribute a join pg_class c on c.oid=a.attrelid where a.attname='tenant_id' and c.relkind in ('r','p')"); [ "$seen" -ge 1 ] || fail "一張表都沒檢查到"
g=$(check); echo "  檢查了 $seen 張：${g:-全部合格}"; want "體檢" "$g" ""
own "grant select on events_2026_12 to app"; e1=$(app "begin; set local app.tenant='1'; select count(*) from events; commit"); e2=$(app "begin; set local app.tenant='1'; select count(*) from events_2026_12; commit")
echo "  有人把 12 月那一份直接授權給 app：從上層看 $e1 列，直接看 $e2 列"; want "分割" "$e1/$e2" "10/30"
own "create table refunds(id int, tenant_id int, amount int)"; g=$(check); echo "  再新增一張 refunds 之後："; echo "$g" | sed 's/^/    /'; want "體檢變紅" "$(echo "$g" | wc -l | xargs)" "2"
echo "PASS ch16/pg.sh"
