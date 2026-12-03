-- 比例指標的分母陷阱：六個都可能被叫成「手機轉換率」的數字（基準期；Ch 38）
-- 只有 A 是指標字典的 MET-15（sql/met15_mobile_conversion.sql）。B～E 不是算錯，是回答了別的問題，
-- 錯在把它們貼上同一個名字，或拿去和 MET-15 的目標值比；F 是真的算錯：分子是手機、分母是全部，兩邊不同母體。
--   A session ：手機進頁的 session 中，訂成的比例（MET-15）
--   B event   ：手機的 booking_created 事件列數 ÷ 手機的 booking_page_viewed 事件列數（重訂會算兩次）
--   C user    ：用手機進過頁的使用者中，用手機訂成過的比例（三個月累積，同一人進十次只算一次）
--   D user_any：用手機進過頁的使用者中，「用任何裝置」訂成過的比例（手機看、電腦訂的人也算進來）
--   E share   ：訂成的 session 中，手機占多少（分母換成全部訂成的 session，這是「占比」不是「轉換率」）
--   F wrong   ：手機訂成的 session ÷ 全部進頁的 session（分子是手機、分母是全部，兩邊不同母體）
-- 最後一列附上桌機的 A，讓「手機比桌機低多少」有得比。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(user_id) AS user_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MAX(name = 'booking_page_viewed') AS viewed,
         MAX(name = 'booking_created') AS created
  FROM events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY session_id
),
mobile_users AS (SELECT DISTINCT user_id FROM s WHERE viewed = 1 AND device = 'mobile'),
rows AS (
  SELECT 'A session（MET-15）' AS variant,
         (SELECT SUM(created) FROM s WHERE viewed = 1 AND device = 'mobile') AS numerator,
         (SELECT COUNT(*) FROM s WHERE viewed = 1 AND device = 'mobile') AS denominator
  UNION ALL
  SELECT 'B event',
         (SELECT COUNT(*) FROM events WHERE name = 'booking_created' AND json_extract(props, '$.device') = 'mobile'),
         (SELECT COUNT(*) FROM events WHERE name = 'booking_page_viewed' AND json_extract(props, '$.device') = 'mobile')
  UNION ALL
  SELECT 'C user（手機訂成）',
         (SELECT COUNT(DISTINCT user_id) FROM s WHERE created = 1 AND device = 'mobile'),
         (SELECT COUNT(*) FROM mobile_users)
  UNION ALL
  SELECT 'D user_any（任何裝置訂成）',
         (SELECT COUNT(DISTINCT s.user_id) FROM s JOIN mobile_users m ON m.user_id = s.user_id WHERE s.created = 1),
         (SELECT COUNT(*) FROM mobile_users)
  UNION ALL
  SELECT 'E share（手機占訂成 session）',
         (SELECT SUM(created) FROM s WHERE viewed = 1 AND device = 'mobile'),
         (SELECT SUM(created) FROM s WHERE viewed = 1)
  UNION ALL
  SELECT 'F wrong（分子手機、分母全部）',
         (SELECT SUM(created) FROM s WHERE viewed = 1 AND device = 'mobile'),
         (SELECT COUNT(*) FROM s WHERE viewed = 1)
  UNION ALL
  SELECT '對照：桌機 session',
         (SELECT SUM(created) FROM s WHERE viewed = 1 AND device = 'web'),
         (SELECT COUNT(*) FROM s WHERE viewed = 1 AND device = 'web')
)
SELECT variant, numerator, denominator, ROUND(100.0 * numerator / denominator, 1) AS pct FROM rows;
