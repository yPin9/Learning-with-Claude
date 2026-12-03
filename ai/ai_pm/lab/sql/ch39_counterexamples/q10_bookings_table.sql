-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q10.csv 這 10 列抓得到常見錯誤。
-- 錯：試點期的預約去 bookings 表找 —— bookings 只有基準期（data/README.md：試點期的預約沒有放進這張表），
--     JOIN pilot_assignments 之後只會拿到 2026-09～11 的表單預約，而且沒有 nl。
SELECT a.arm, b.created_via, SUM(b.status <> 'cancelled') AS not_cancelled, SUM(b.status = 'released') AS released,
       ROUND(100.0 * SUM(b.status = 'released') / SUM(b.status <> 'cancelled'), 1) AS ghost_pct
FROM bookings AS b JOIN pilot_assignments AS a ON a.tenant_id = b.tenant_id
GROUP BY a.arm, b.created_via ORDER BY a.arm, b.created_via;
