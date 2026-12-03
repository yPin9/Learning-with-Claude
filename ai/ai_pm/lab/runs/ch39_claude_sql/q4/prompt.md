你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：每家租戶 2026 年 11 月最常被訂的兩間會議室是哪兩間、容量多大、占該租戶 11 月預約的多少？請用 window function（例如 ROW_NUMBER、SUM ... OVER）寫。

定義：
- 資料用 bookings 表；「11 月」看 created_ts，2026-11-01 到 2026-11-30（台北時間，整天都算）。後來被取消或釋放的預約也算。
- 每家租戶依會議室的預約數由多到少排名；預約數相同時，房名（room）字串小的排前面；每家取前 2 名（rank 1、2）。
- capacity 是該租戶那間會議室的容量（rooms 表）。
- pct_of_tenant＝該會議室的預約數 ÷ 該租戶 11 月全部預約數 × 100，四捨五入到小數一位。

輸出欄位（照這個順序與名稱）：tenant_id, rank, room, capacity, bookings, pct_of_tenant
排序：tenant_id、rank。

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
