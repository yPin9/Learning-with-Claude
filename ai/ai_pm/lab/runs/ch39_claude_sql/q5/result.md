```sql
WITH pa AS (
  SELECT tenant_id, arm
  FROM pilot_assignments
),
raw AS (
  SELECT 'pre' AS period, e.tenant_id,
         json_extract(e.props, '$.session_id') AS session_id, e.name
  FROM events e
  WHERE e.name IN ('booking_page_viewed', 'booking_created')
  UNION ALL
  SELECT 'pilot' AS period, p.tenant_id,
         json_extract(p.props, '$.session_id') AS session_id, p.name
  FROM pilot_events p
  WHERE p.name IN ('booking_page_viewed', 'booking_created')
),
sess AS (
  SELECT r.period, pa.arm, r.tenant_id, r.session_id,
         MAX(r.name = 'booking_page_viewed') AS viewed,
         MAX(r.name = 'booking_created')     AS created
  FROM raw r
  JOIN pa ON pa.tenant_id = r.tenant_id
  WHERE r.session_id IS NOT NULL
  GROUP BY r.period, pa.arm, r.tenant_id, r.session_id
),
agg AS (
  SELECT arm,
         SUM(period = 'pre'   AND viewed = 1)                 AS pre_sessions,
         SUM(period = 'pre'   AND viewed = 1 AND created = 1) AS pre_converted,
         SUM(period = 'pilot' AND viewed = 1)                 AS pilot_sessions,
         SUM(period = 'pilot' AND viewed = 1 AND created = 1) AS pilot_converted
  FROM sess
  GROUP BY arm
),
rates AS (
  SELECT arm, pre_sessions, pre_converted, pilot_sessions, pilot_converted,
         1.0 * pre_converted   / NULLIF(pre_sessions, 0)   AS pre_rate,
         1.0 * pilot_converted / NULLIF(pilot_sessions, 0) AS pilot_rate
  FROM agg
),
final AS (
  SELECT arm, pre_sessions, pre_converted,
         ROUND(pre_rate * 100, 1)                AS pre_pct,
         pilot_sessions, pilot_converted,
         ROUND(pilot_rate * 100, 1)              AS pilot_pct,
         ROUND((pilot_rate - pre_rate) * 100, 1) AS change_pp,
         CASE arm WHEN 'control' THEN 1 WHEN 'treatment' THEN 2 END AS ord
  FROM rates
  UNION ALL
  SELECT 'did', NULL, NULL, NULL, NULL, NULL, NULL,
         ROUND((
           (SELECT pilot_rate - pre_rate FROM rates WHERE arm = 'treatment')
         - (SELECT pilot_rate - pre_rate FROM rates WHERE arm = 'control')
         ) * 100, 1),
         3
)
SELECT arm, pre_sessions, pre_converted, pre_pct,
       pilot_sessions, pilot_converted, pilot_pct, change_pp
FROM final
ORDER BY ord;
```

- 我用 `(tenant_id, session_id)` 當作一個 session。`session_id` 是 NULL 的事件不算。一個 session 只要有 `booking_page_viewed` 就算進分母，不看事件順序；同一個 session 裡也有 `booking_created` 才算轉換。
- schema.md 說 `events` 只有基準期資料、`pilot_events` 只有試點期資料，所以兩張表都沒有再用日期過濾。基準期的 `events` 也只保留這 20 家試點租戶，組別從 `pilot_assignments.arm` 對過來。
- treatment 組的預約如果是用一句話功能建立的，我假設也會記成 `booking_created` 事件，所以一樣算轉換，不另外區分建立方式。
- 我沒有用 `metric_events` view，直接查 `events` 和 `pilot_events`，照題目的定義處理，也不必靠 view 怎麼填 `arm`。
- 如果某組的分母是 0，轉換率會變成 NULL，查詢不會因為除以 0 而出錯。