#!/usr/bin/env bash
# 真的 PostgreSQL：交易上限會不會中斷、會不會被自己關掉。沒有容器工具時以 77 結束。
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/pg.sh
pg_start
fail() { echo "FAIL $*"; exit 1; }
as() { docker exec -i "$PGC" psql -X -q -A -t -h 127.0.0.1 -d postgres -U importer 2>&1 || true; }
rows() { pg_sql "select count(*) from events where note='$1'"; }
echo "[PostgreSQL $(pg_sql 'show server_version')] 上限設在 importer 這個帳號上"
pg_sql "create role importer login password 'lab'; create table events(id bigint generated always as identity, note text); grant insert, select on events to importer; alter role importer set transaction_timeout='8s'"

out=$(echo "begin; insert into events(note) values ('一次拖 9 秒'); select pg_sleep(9); commit;" | as)
case "$out" in *"transaction timeout"*) ;; *) fail "9 秒的交易沒有被中斷：$out";; esac
echo "  一次拖 9 秒      連線中斷，留下 $(rows '一次拖 9 秒') 筆"
echo "    $(echo "$out" | grep FATAL)"

out=$(printf '%s\n' "begin;" "insert into events(note) values ('兩段各 5 秒');" "select pg_sleep(5);" "select pg_sleep(5);" "commit;" | as)
case "$out" in *"transaction timeout"*) ;; *) fail "合計 10 秒的交易沒有被中斷：$out";; esac
echo "  兩段各 5 秒      連線中斷，留下 $(rows '兩段各 5 秒') 筆"

out=$(printf '%s\n' "set transaction_timeout=0;" "begin;" "insert into events(note) values ('自己關掉上限');" "select pg_sleep(9);" "commit;" | as)
[ "$(rows '自己關掉上限')" = 1 ] || fail "預期關掉上限後寫得進去：$out"
echo "  先把上限設成 0   沒有中斷，留下 1 筆"
echo "  管理帳號的上限   $(pg_sql 'show transaction_timeout')（0 是沒有上限）"
