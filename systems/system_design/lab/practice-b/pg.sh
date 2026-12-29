#!/usr/bin/env bash
# 選配：把參考解答放進真的 PostgreSQL。沒有容器工具時以 77 結束，代表沒有執行。不在 run.sh 裡。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start -c max_connections=20 -c autovacuum=off
fail() { echo "FAIL $*"; exit 1; }
want() { [ "$2" = "$3" ] || fail "$1：預期 ${3}，得到 ${2}"; echo "  $1：$2"; }
app() { PGUSER_=app pg_sql "begin; set local app.tenant = '$1'; $2; commit"; }
{ cat practice-b/pg.sql; echo 'checkpoint; vacuum analyze parcels; vacuum analyze events; vacuum analyze tenant_daily;'; } > "${TMPDIR:-/tmp}/sdb-$$.sql"; pg_file "${TMPDIR:-/tmp}/sdb-$$.sql"; rm "${TMPDIR:-/tmp}/sdb-$$.sql"
echo "[PostgreSQL $(pg_sql 'show server_version')] $(PGUSER_=postgres pg_sql "set role keeper; select count(*) from events") 筆事件、$(pg_sql "select count(*) from pg_inherits where inhparent='events'::regclass") 份"

echo "[查詢] 用 app 帳號跑，翻幾份、碰幾頁、走什麼"
look() {   # 名稱 SQL [哪家店]；同一條連線先跑一次暖身，再量第二次
  app "${3:-6}" "set local enable_seqscan=off; set local enable_bitmapscan=off; $2; explain (analyze, buffers, costs off, timing off, summary off) $2" > "$T"
  n=$(grep -E 'Scan.* on events_[0-9]' "$T" | grep -vc "never executed" || true); b=$(grep -oE 'shared hit=[0-9]+' "$T" | head -1 | cut -d= -f2); how=$(grep -oE 'Index Only Scan|Index Scan|Seq Scan' "$T" | sort | uniq -c | sort -rn | head -1 | awk '{$1="";print substr($0,2)}')
  echo "  $1 翻 $n 份，碰 $b 頁，$how"
}
T="$(mktemp)"; trap 'rm -f "$T"; pg_stop' EXIT
look "Q1 一件的歷程，帶月份  " "select status, occurred_at, location from events where parcel_id=23005 and parcel_month='2026-12-01' order by occurred_at"; [ "$n/$how" = "1/Index Only Scan" ] || fail "Q1 應該只翻一份而且不回表"
pg_sql "create unique index narrow on events(parcel_id, occurred_at, status, parcel_month) include (location); drop index events_history"; pg_sql checkpoint; pg_sql "vacuum analyze events"
look "Q1 索引少了 tenant_id" "select status, occurred_at, location from events where parcel_id=23005 and parcel_month='2026-12-01' order by occurred_at"; [ "$how" = "Index Scan" ] || fail "索引少了 tenant_id 應該要回主表"
pg_sql "create unique index events_history on events(parcel_id, occurred_at, status, parcel_month) include (location, tenant_id); drop index narrow"; pg_sql checkpoint; pg_sql "vacuum analyze events"
look "Q1 忘了帶月份          " "select status, occurred_at, location from events where parcel_id=23005 order by occurred_at"; [ "$n" = 24 ] || fail "沒帶月份應該翻 24 份"
look "Q5 某一天簽收          " "select parcel_id, occurred_at from events where status='delivered' and tenant_id=6 and occurred_at >= '2026-12-05' and occurred_at < '2026-12-06'"
look "Q6 變更清單，不帶月份  " "select id, parcel_id, status from events where tenant_id=99 and id > 100000 order by id limit 500" 99; grep -q "tenant_id_id_" "$T" || fail "Q6 沒有用到 (tenant_id, id)"

echo "[防線]"
want "同一筆事件換個收到時間再寫一次，多了幾筆" "$(pg_sql "set role keeper; with x as (insert into events(parcel_id, tenant_id, status, occurred_at, received_at, location, parcel_month) select parcel_id, tenant_id, status, occurred_at, now(), location, parcel_month from events where parcel_id=23005 on conflict do nothing returning 1) select count(*) from x")" 0
want "app 設成 6 號店，看得到幾家店的事件" "$(app 6 "select count(distinct tenant_id) from events")" 1
want "統計檢視表，看得到幾家店" "$(app 6 "select count(*) from tenant_daily_total")" 1
if e=$(app 6 "select count(*) from events_2026_12" 2>&1); then fail "app 讀得到子分割"; else echo "  app 直接讀子分割：$(echo "$e" | head -1)"; fi
if e=$(PGUSER_=app pg_sql "select count(*) from events" 2>&1); then fail "沒設租戶卻查得到"; else echo "  忘了設租戶：$(echo "$e" | head -1)"; fi
pg_sql "alter table events detach partition events_2025_01; drop table events_2025_01"; want "丟掉最舊的一份之後，剩幾份" "$(pg_sql "select count(*) from pg_inherits where inhparent='events'::regclass")" 23
echo "PASS practice-b/pg.sh"
