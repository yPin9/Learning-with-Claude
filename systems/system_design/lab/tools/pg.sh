# 用拋棄式容器跑真的 PostgreSQL。用法：在 chNN/pg.sh 裡 source 這個檔案，再呼叫 pg_start。
# 沒有 Docker 時印出原因並以 77 結束，代表「跳過」，不是通過。不開對外 port，結束時只刪自己建的容器。
PG_IMAGE="${PG_IMAGE:-postgres:18.7-alpine}"
PGC=""

pg_start() {   # pg_start [postgres 參數…]，例如 pg_start -c max_connections=50
  command -v docker >/dev/null 2>&1 || { echo "SKIP 找不到 docker 指令；這一段需要 Docker，沒有執行"; exit 77; }
  docker info >/dev/null 2>&1 || { echo "SKIP docker 指令在，但連不到服務；先啟動 Docker 再重跑"; exit 77; }
  PGC="$(docker run -d --rm --label sdlab=1 --network none --memory 512m --cpus 2 -e POSTGRES_PASSWORD=lab "$PG_IMAGE" -c fsync=off -c synchronous_commit=off "$@")" \
    || { echo "SKIP 無法啟動 ${PG_IMAGE}（第一次要連網下載映像）"; exit 77; }
  trap pg_stop EXIT
  # 映像初始化時會先開一個暫時的伺服器，只聽 unix socket；用 127.0.0.1 才等得到正式的那一個
  for _ in $(seq 1 100); do docker exec "$PGC" pg_isready -q -h 127.0.0.1 -U postgres && return 0; sleep 0.2; done
  echo "ERROR PostgreSQL 20 秒內沒有就緒"; docker logs "$PGC" 2>&1 | tail -5; exit 1
}

pg_stop() { [ -n "$PGC" ] && docker rm -fv "$PGC" >/dev/null 2>&1; PGC=""; return 0; }

# pg_sql "SQL" [psql 參數…]：一個連線跑完；出錯就回傳非 0。pg_file 檔案：從標準輸入餵。
pg_sql() { local q="$1"; shift; docker exec -i "$PGC" psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -d postgres -U "${PGUSER_:-postgres}" "$@" -c "$q"; }
pg_file() { docker exec -i "$PGC" psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -d postgres -U "${PGUSER_:-postgres}" < "$1"; }
# pg_bench 腳本檔 [pgbench 參數…]：映像內建 pgbench，可以產生並行負載
pg_bench() { local f="$1"; shift; docker exec -i "$PGC" sh -c 'cat > /tmp/b.sql' < "$f"; docker exec "$PGC" pgbench -n -h 127.0.0.1 -U postgres -f /tmp/b.sql "$@" postgres; }
