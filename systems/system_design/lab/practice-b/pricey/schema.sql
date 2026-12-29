-- 「全部都買」的設計。這一份 PostgreSQL 與 SQLite 都看得懂；分割、列級安全與檢視表在 PostgreSQL 的寫法見 pg.sql。
CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, tracking_no TEXT NOT NULL, carrier INTEGER NOT NULL,
  recipient TEXT, phone TEXT,                     -- 結案 180 天後清空，所以可以是空的；只存在這張表
  cod_amount INTEGER NOT NULL, created_at TEXT NOT NULL,
  parcel_month TEXT NOT NULL);                    -- 建單時算一次，之後大家都抄這個值，不從 created_at 重算
CREATE UNIQUE INDEX parcels_tracking ON parcels(tracking_no);
CREATE INDEX parcels_recent ON parcels(tenant_id, created_at);                                 -- Q4

CREATE TABLE events(id INTEGER PRIMARY KEY, parcel_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL, status TEXT NOT NULL,
  occurred_at TEXT NOT NULL, received_at TEXT NOT NULL, location TEXT NOT NULL,
  parcel_month TEXT NOT NULL,                     -- 分割用；每個唯一鍵和 Q1～Q3 都要帶
  raw TEXT);                                      -- 原始訊息留在同一列，查起來方便
CREATE UNIQUE INDEX events_history ON events(parcel_id, occurred_at, status, parcel_month) INCLUDE (location, tenant_id);  -- Q1～Q3，兼擋重複
CREATE UNIQUE INDEX events_changes ON events(tenant_id, id, parcel_month);                     -- Q6；PostgreSQL 上取代主鍵（Ch 24）
CREATE INDEX events_cod ON events(tenant_id, occurred_at, parcel_id) WHERE status = 'delivered';               -- Q5，八筆只收一筆

CREATE TABLE jobs(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting',
  visible_at TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0, useless_after TEXT, last_error TEXT);
CREATE INDEX jobs_next ON jobs(visible_at) WHERE state = 'waiting';

CREATE TABLE tenant_daily(tenant_id INTEGER NOT NULL, day TEXT NOT NULL, bucket INTEGER NOT NULL DEFAULT 0,
  events INTEGER NOT NULL, delivered INTEGER NOT NULL, PRIMARY KEY(tenant_id, day, bucket));
CREATE VIEW tenant_daily_total AS SELECT tenant_id, day, SUM(events) AS events, SUM(delivered) AS delivered FROM tenant_daily GROUP BY tenant_id, day;
