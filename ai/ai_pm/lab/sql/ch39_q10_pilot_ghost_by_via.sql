-- Ch 39 Q10：試點期的幽靈預約率，依組別與建立方式（表單 form／一句話 nl）（參考答案；PM 定稿）
-- 注意：試點期（模擬的 2027-01）的預約沒有放進 bookings 表，只以事件存在 pilot_events（data/README.md 的 bookings 一節）。
-- 一筆預約＝一個 booking_created（props.booking_id）；被取消＝同一個 booking_id 有 booking_cancelled；
-- 被釋放（幽靈預約）＝同一個 booking_id 有 no_show_released。分母不含取消的（同 MET-10）。
-- 加總核對：treatment 兩列合計應等於 MET-10 pilot treatment（183／797），control 等於 166／928（KEY_NUMBERS.md）。
WITH created AS (
  SELECT a.arm, json_extract(p.props, '$.booking_id') AS booking_id, json_extract(p.props, '$.created_via') AS created_via
  FROM pilot_events AS p JOIN pilot_assignments AS a ON a.tenant_id = p.tenant_id
  WHERE p.name = 'booking_created'
),
fate AS (
  SELECT json_extract(props, '$.booking_id') AS booking_id,
         MAX(name = 'booking_cancelled') AS cancelled, MAX(name = 'no_show_released') AS released
  FROM pilot_events WHERE name IN ('booking_cancelled', 'no_show_released')
  GROUP BY booking_id
)
SELECT c.arm, c.created_via,
       SUM(COALESCE(f.cancelled, 0) = 0) AS not_cancelled,
       SUM(COALESCE(f.cancelled, 0) = 0 AND COALESCE(f.released, 0) = 1) AS released,
       ROUND(100.0 * SUM(COALESCE(f.cancelled, 0) = 0 AND COALESCE(f.released, 0) = 1) / SUM(COALESCE(f.cancelled, 0) = 0), 1) AS ghost_pct
FROM created AS c LEFT JOIN fate AS f ON f.booking_id = c.booking_id
GROUP BY c.arm, c.created_via
ORDER BY c.arm, c.created_via;
