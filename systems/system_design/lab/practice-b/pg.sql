-- 參考解答在 PostgreSQL 的樣子。文字型的時間換成 timestamptz，月份換成 date。
create role app login; create role keeper bypassrls;     -- app 給網站用；keeper 給遷移、回填與到期刪除用
create table parcels(id bigint primary key, tenant_id int not null, tracking_no text not null unique, recipient text, phone text,
  created_at timestamptz not null, parcel_month date not null);
create index parcels_recent on parcels(tenant_id, created_at);
create table events(id bigint generated always as identity, parcel_id bigint not null, tenant_id int not null, status text not null,
  occurred_at timestamptz not null, received_at timestamptz not null, location text not null, parcel_month date not null, raw_file text, raw_line int)
  partition by range (parcel_month);
select format('create table events_%s partition of events for values from (%L) to (%L)', to_char(m,'YYYY_MM'), m::date, (m + interval '1 month')::date)
  from generate_series('2025-01-01'::date, '2026-12-01', interval '1 month') m \gexec
create unique index events_history on events(parcel_id, occurred_at, status, parcel_month) include (location, tenant_id);  -- 政策會替每個查詢加上 tenant_id，索引裡沒有它就要回主表
create unique index events_changes on events(tenant_id, id, parcel_month);          -- 取代主鍵：分割表的每個唯一鍵都要含分割欄位
create index events_cod on events(tenant_id, occurred_at, parcel_id) where status = 'delivered';
create table tenant_daily(tenant_id int, day date, bucket int, events bigint not null, delivered bigint not null, primary key(tenant_id, day, bucket));
create view tenant_daily_total with (security_invoker = true) as
  select tenant_id, day, sum(events) as events, sum(delivered) as delivered from tenant_daily group by tenant_id, day;
do $$ declare t text; begin foreach t in array array['parcels','events','tenant_daily'] loop
  execute format('alter table %s enable row level security', t); execute format('alter table %s force row level security', t);
  execute format('create policy own on %s using (tenant_id = current_setting(''app.tenant'')::int)', t);
  execute format('grant select, insert, update on %s to app', t); execute format('grant select, insert, update, delete on %s to keeper', t); end loop; end $$;
grant select on tenant_daily_total to app;                                  -- 只授權母表；子分割一張都不給

-- 99 號是很小的店，每月 2 件
insert into parcels select p, case when p % 500 = 0 then 99 else 1 + p % 20 end, 'TW' || p, '收件人' || p, '0900000000', m + interval '3 days', m::date
  from generate_series(0, 23) k, lateral (select '2025-01-01'::date + k * interval '1 month' as m) x, generate_series(k * 1000 + 1, (k + 1) * 1000) p;
insert into events(parcel_id, tenant_id, status, occurred_at, received_at, location, parcel_month)
  select id, tenant_id, (array['created','picked_up','at_origin_hub','line_haul','at_dest_hub','loaded','out_for_delivery','delivered'])[s],
         created_at + s * interval '5 hours', created_at + s * interval '5 hours 10 minutes', '站' || s, parcel_month from parcels, generate_series(1, 8) s order by 4, 1;
insert into tenant_daily select t, '2026-12-20', b, 10, 1 from generate_series(1, 20) t, generate_series(0, 15) b;
