WITH b AS (
  SELECT
    status,
    CAST(julianday(date(start_ts)) - julianday(date(created_ts)) AS INTEGER) AS lead_days
  FROM bookings
),
bucketed AS (
  SELECT
    CASE
      WHEN lead_days = 0 THEN '0 當天'
      WHEN lead_days BETWEEN 1 AND 6 THEN '1-6 天'
      WHEN lead_days >= 7 THEN '7+ 天'
      ELSE '異常（負值或NULL）'
    END AS lead_bucket,
    status
  FROM b
)
SELECT
  lead_bucket,
  SUM(status <> 'cancelled')  AS not_cancelled,
  SUM(status = 'released')    AS released,
  ROUND(100.0 * SUM(status = 'released')
        / NULLIF(SUM(status <> 'cancelled'), 0), 1) AS ghost_pct
FROM bucketed
GROUP BY lead_bucket
ORDER BY lead_bucket;
