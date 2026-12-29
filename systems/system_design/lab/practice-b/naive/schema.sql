-- 每一塊單獨看都說得通，合起來會出事。
CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, tracking_no TEXT NOT NULL, carrier INTEGER NOT NULL,
  recipient TEXT, phone TEXT, cod_amount INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE UNIQUE INDEX parcels_tracking ON parcels(tracking_no);
CREATE INDEX parcels_recent ON parcels(tenant_id, created_at);

CREATE TABLE events(id INTEGER PRIMARY KEY, parcel_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL, status TEXT NOT NULL,
  occurred_at TEXT NOT NULL, received_at TEXT NOT NULL, location TEXT NOT NULL, received_month TEXT NOT NULL, phone TEXT);
CREATE UNIQUE INDEX events_once ON events(parcel_id, occurred_at, status, received_month);
CREATE INDEX events_history ON events(parcel_id, occurred_at, status, location);
CREATE INDEX events_time ON events(occurred_at, tenant_id, status);                            -- 選擇性最高的放最前面

CREATE TABLE tenant_daily(tenant_id INTEGER, day TEXT, events INTEGER, delivered INTEGER, PRIMARY KEY(tenant_id, day));
