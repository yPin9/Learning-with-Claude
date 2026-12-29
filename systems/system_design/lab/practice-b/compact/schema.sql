-- 另一種合理的答案：不分割、不拆桶，用快取換資料庫的餘裕。
CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, tracking_no TEXT NOT NULL, carrier INTEGER NOT NULL,
  recipient TEXT, phone TEXT, cod_amount INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE UNIQUE INDEX parcels_tracking ON parcels(tracking_no);
CREATE INDEX parcels_recent ON parcels(tenant_id, created_at);

CREATE TABLE events(id INTEGER PRIMARY KEY, parcel_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL, status TEXT NOT NULL,
  occurred_at TEXT NOT NULL, received_at TEXT NOT NULL, location TEXT NOT NULL, raw_file TEXT, raw_line INTEGER);
CREATE UNIQUE INDEX events_history ON events(parcel_id, occurred_at, status) INCLUDE (location, tenant_id);
CREATE INDEX events_changes ON events(tenant_id, id);
CREATE INDEX events_report ON events(tenant_id, status, occurred_at, parcel_id);               -- 會計之後想查「已退回」也用得上

CREATE TABLE jobs(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting',
  visible_at TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0, useless_after TEXT, last_error TEXT);

CREATE TABLE tenant_daily(tenant_id INTEGER NOT NULL, day TEXT NOT NULL, events INTEGER NOT NULL, delivered INTEGER NOT NULL,
  PRIMARY KEY(tenant_id, day));                   -- 每晚重算一次，後台標明「資料到昨天」
