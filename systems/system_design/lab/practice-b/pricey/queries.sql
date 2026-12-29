-- Q1 查詢頁：一件的歷程。月份來自第一步用單號找到的那一列
SELECT status, occurred_at, location FROM events WHERE parcel_id = :parcel AND parcel_month = :month ORDER BY occurred_at;
-- Q2 API：最新狀態
SELECT status, occurred_at FROM events WHERE parcel_id = :parcel AND parcel_month = :month ORDER BY occurred_at DESC LIMIT 1;
-- Q3 匯入：這筆有沒有收過
SELECT 1 FROM events WHERE parcel_id = :parcel AND occurred_at = :at AND status = :status AND parcel_month = :month;
-- Q4 後台：最近 50 件
SELECT id, tracking_no, created_at FROM parcels WHERE tenant_id = :tenant ORDER BY created_at DESC LIMIT 50;
-- Q5 會計：某一天簽收的包裹。故意不帶月份：上個月建單、今天才簽收的也要算
SELECT parcel_id, occurred_at FROM events WHERE tenant_id = :tenant AND status = 'delivered' AND occurred_at >= :day AND occurred_at < :next;
-- Q6 變更清單。故意不帶月份：八月建單、今天才退回的，也是今天的變更
SELECT id, parcel_id, status FROM events WHERE tenant_id = :tenant AND id > :after ORDER BY id LIMIT 500;
