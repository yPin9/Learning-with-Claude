-- Q1 查詢頁：一件的歷程
SELECT status, occurred_at, location FROM events WHERE parcel_id = :parcel ORDER BY occurred_at;
-- Q2 API：最新狀態
SELECT status, occurred_at FROM events WHERE parcel_id = :parcel ORDER BY occurred_at DESC LIMIT 1;
-- Q3 匯入：這筆有沒有收過
SELECT 1 FROM events WHERE parcel_id = :parcel AND occurred_at = :at AND status = :status;
-- Q4 後台：最近 50 件
SELECT id, tracking_no, created_at FROM parcels WHERE tenant_id = :tenant ORDER BY created_at DESC LIMIT 50;
-- Q5 會計：某一天簽收的包裹
SELECT parcel_id, occurred_at FROM events WHERE tenant_id = :tenant AND status = 'delivered' AND occurred_at >= :day AND occurred_at < :next;
-- Q6 變更清單：某個編號之後的 500 筆
SELECT id, parcel_id, status FROM events WHERE tenant_id = :tenant AND id > :after ORDER BY id LIMIT 500;
