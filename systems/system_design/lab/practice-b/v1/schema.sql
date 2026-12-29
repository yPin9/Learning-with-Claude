-- 現況。這是起點，不是範本。SQLite 能跑；可以用 PostgreSQL 的 INCLUDE，檢查台會轉換。
CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, tracking_no TEXT NOT NULL, carrier INTEGER NOT NULL,
  recipient TEXT, phone TEXT, cod_amount INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE events(id INTEGER PRIMARY KEY, parcel_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL, status TEXT NOT NULL,
  occurred_at TEXT NOT NULL, received_at TEXT NOT NULL, location TEXT NOT NULL, raw TEXT);
CREATE TABLE tenant_daily(tenant_id INTEGER, day TEXT, events INTEGER, delivered INTEGER, PRIMARY KEY(tenant_id, day));

CREATE UNIQUE INDEX parcels_tracking ON parcels(tracking_no);
CREATE INDEX events_parcel ON events(parcel_id);
CREATE INDEX events_tenant ON events(tenant_id);
