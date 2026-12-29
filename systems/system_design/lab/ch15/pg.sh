#!/usr/bin/env bash
# 真的 PostgreSQL：熱點列、按月分割後的刪除、少一個條件的查詢、唯一約束。沒有容器工具時以 77 結束。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start -c max_connections=30 -c max_wal_size=2GB -c max_parallel_workers_per_gather=0
T="$(mktemp -d)"; trap 'rm -rf "$T"; pg_stop' EXIT
fail() { echo "FAIL $*"; exit 1; }
echo "[PostgreSQL $(pg_sql 'show server_version')] 以下為真的執行結果；fsync 已關閉，只能比倍數"

# ---- 熱點列：8 條連線，每筆交易另外有 5 ms 的事要做 ----
pg_sql "create table daily(tenant int, day date, bucket int, n bigint not null default 0, primary key(tenant, day, bucket));
insert into daily select 835, '2026-11-12', b from generate_series(0,15) b"
up() { echo "update daily set n=n+1 where tenant=835 and day='2026-11-12' and bucket=$1;"; }
hot() {  # 名稱 桶 交易前段ms 交易後段ms
  { echo "\\set b $2"; echo "begin;"; [ "$3" = 0 ] || echo "select pg_sleep($3);"; up :b; [ "$4" = 0 ] || echo "select pg_sleep($4);"; echo "commit;"; } > "$T/h.sql"
  pg_sql "update daily set n=0"; pg_bench "$T/h.sql" -c 8 -j 2 -T 2 >"$T/out"
  tps=$(awk '/^tps/{print int($3)}' "$T/out"); done_=$(awk -F: '/actually processed/{print $2+0}' "$T/out"); sum=$(pg_sql "select sum(n) from daily")
  [ "$done_" = "$sum" ] || fail "$1：做了 $done_ 筆，統計加總卻是 $sum"
  [ -n "${base:-}" ] || base=$tps
  printf '  %s  %5d 次/秒  %4.1f 倍\n' "$1" "$tps" "$(echo "$tps $base" | awk '{print $1/$2}')"
}
echo "[熱點列] 8 條連線都在替同一家店記一筆；5 ms 是交易裡的其他工作"
hot "先改統計，再做別的事（現況）    " 0 0 0.005;                 a=$tps
hot "先做別的事，最後才改統計        " 0 0.005 0;                 b=$tps
hot "同上，但提交要多等 3 ms         " 0 0.005 0.003;             c=$tps
hot "拆 16 桶，仍然先改統計          " "random(0,15)" 0 0.005;    d=$tps
hot "拆 16 桶，最後才改，提交多等 3 ms" "random(0,15)" 0.005 0.003; e=$tps
[ "$d" -gt $((a * 3)) ] && [ "$b" -gt $((a * 3)) ] && [ "$e" -gt "$c" ] || fail "順序和預期不同：$a $b $c $d $e"

# ---- 28 個月的事件：一張大表 vs 按月分割 ----
cat > "$T/load.sql" <<'S'
create table plain(parcel_id bigint, parcel_month date not null, occurred_at timestamptz, status text, location text);
create table events(like plain) partition by range (parcel_month);
select format('create table events_%s partition of events for values from (%L) to (%L)', to_char(m,'YYYY_MM'), m::date, (m + interval '1 month')::date)
  from generate_series('2024-09-01'::date, '2026-12-01', interval '1 month') m \gexec
insert into plain select p, m, m + (p % 28) * interval '1 day' + s * interval '5 hours', 'status' || s, '站' || lpad((p*s % 120)::text, 3, '0')
  from generate_series(0,27) k, lateral (select ('2024-09-01'::date + k * interval '1 month')::date m) x, generate_series(k*2500+1, (k+1)*2500) p, generate_series(1,8) s order by 3;
insert into events select * from plain;
create index plain_history on plain(parcel_id, occurred_at, status, location);
create index events_history on events(parcel_id, occurred_at, status, location);
create function cost(q text) returns text language plpgsql as $$
declare t timestamptz := clock_timestamp(); w pg_lsn := pg_current_wal_insert_lsn();
begin execute q; return format('%s ms，交易日誌 %s KB', round(extract(epoch from clock_timestamp()-t)*1000), round(pg_wal_lsn_diff(pg_current_wal_insert_lsn(), w)/1024)); end $$;
vacuum analyze plain; vacuum analyze events;
S
pg_file "$T/load.sql"
rows=$(pg_sql "select count(*) from events"); parts=$(pg_sql "select count(*) from pg_inherits where inhparent='events'::regclass")
[ "$rows/$parts" = "560000/28" ] || fail "預期 560000 列、28 份，得到 $rows/$parts"
echo "[少一個條件] $rows 筆事件、$parts 個月份；查一件的八筆歷程（parcel_id=60001）"
look() {  # 先跑一次暖身（第一次會多讀系統目錄），量第二次。分割很小時兩種走法成本相近，固定一種才比得了頁數
  pg_sql "set enable_bitmapscan=off; $2; explain (analyze, buffers, costs off, timing off, summary off) $2" > "$T/p"
  n=$(grep -cE 'Scan.* on (events_[0-9_]+ |plain)' "$T/p"); buf=$(grep -oE 'shared hit=[0-9]+( read=[0-9]+)?' "$T/p" | head -1 | grep -oE '[0-9]+' | awk '{s+=$1} END{print s}'); echo "  $1 翻 $n 份，碰 $buf 頁"
}
look "一張大表                        " "select status, occurred_at, location from plain where parcel_id=60001 order by occurred_at"; p0=$n
look "分割，只給包裹編號              " "select status, occurred_at, location from events where parcel_id=60001 order by occurred_at"; p1=$n
one="select status, occurred_at, location from events where parcel_id=60001 and parcel_month='2026-09-01' order by occurred_at"
look "分割，多給建單月份              " "$one"; p2=$n; b2=$buf
pg_sql "drop index events_history; create index events_history on events(parcel_id, occurred_at, status, location, parcel_month)"; pg_sql "vacuum analyze events"
look "同上，索引裡也放建單月份        " "$one"; b3=$buf
[ "$p0/$p1/$p2" = "1/28/1" ] && [ "$b3" -lt "$b2" ] || fail "預期翻 1/28/1 份而且補欄位後變少，得到 $p0/$p1/${p2}、$b2 → $b3"

echo "[刪掉最舊的一個月] 2 萬筆"
size() { pg_sql "select pg_size_pretty(pg_total_relation_size('plain'))"; }
s0=$(size); r=$(pg_sql "select cost('delete from plain where parcel_month=''2024-09-01''')"); 
l0=$(pg_sql "select pg_current_wal_insert_lsn()"); pg_sql "vacuum plain"; vac=$(pg_sql "select round(pg_wal_lsn_diff(pg_current_wal_insert_lsn(), '$l0')/1024)"); s1=$(size)
echo "  DELETE            ${r}；之後 VACUUM 再寫 $vac KB；表的大小 ${s0} → 清理後 $s1"
r2=$(pg_sql "select cost('alter table events detach partition events_2024_09')"); r3=$(pg_sql "select cost('drop table events_2024_09')")
echo "  DETACH            $r2"; echo "  DROP              $r3"
kb() { echo "$1" | grep -oE '[0-9]+ KB' | cut -d' ' -f1; }
[ "$(kb "$r")" -gt $(( ($(kb "$r2") + $(kb "$r3")) * 5 )) ] || fail "DELETE 的交易日誌沒有明顯比較多"

echo "[會撞牆的地方]"
pg_sql "begin; select count(*) from events; select pg_sleep(1.5); commit" >/dev/null & rep=$!
sleep 0.5; if err=$(pg_sql "set lock_timeout='300ms'; drop table events_2024_10" 2>&1); then fail "報表還在跑，DROP 卻成功了"; else echo "  報表還沒跑完就 DROP：$err"; fi; wait $rep
if err=$(pg_sql "insert into events values(1,'2027-01-01','2027-01-04','created','站001')" 2>&1); then fail "沒有 1 月的分割卻寫得進去"; else echo "  忘了建下個月：$(echo "$err" | head -1)"; fi

echo "[唯一約束] 同一筆事件（包裹 7、同時間、同狀態）送兩次，第二次在下個月才收到"
pg_sql "create table by_got(parcel_id int, parcel_month date, occurred_at timestamptz, status text, received_at timestamptz) partition by range(received_at);
create table by_got_12 partition of by_got for values from ('2026-12-01') to ('2027-01-01'); create table by_got_01 partition of by_got for values from ('2027-01-01') to ('2027-02-01');
create table by_month(like by_got) partition by range(parcel_month); create table by_month_12 partition of by_month for values from ('2026-12-01') to ('2027-01-01')"
if err=$(pg_sql "alter table by_got add unique(parcel_id, occurred_at, status)" 2>&1); then fail "不該允許缺了分割鍵的唯一約束"; else echo "  照收到時間分割：$(echo "$err" | head -1)"; fi
pg_sql "alter table by_got add unique(parcel_id, occurred_at, status, received_at); alter table by_month add unique(parcel_id, occurred_at, status, parcel_month)"
twice() { for g in '2026-12-31 23:58+08' '2027-01-01 09:10+08'; do pg_sql "insert into $1 values(7,'2026-12-01','2026-12-31 20:00+08','delivered','$g') on conflict do nothing"; done; pg_sql "select count(*) from $1"; }
x=$(twice by_got); y=$(twice by_month); echo "    把收到時間加進約束後，存進 $x 筆"; echo "  照建單月份分割：存進 $y 筆"
[ "$x/$y" = "2/1" ] || fail "預期 2/1，得到 $x/$y"
echo "PASS ch15/pg.sh"
