你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：10 月註冊的新使用者，第 2 週還有多少人回來用預約頁？

定義：
- 同期群：users.signup_date 在 2026-10-01 到 2026-10-31（含頭尾）的使用者，不管他有沒有任何事件都算在分母。
- 第 2 週回來：註冊後第 7 到第 13 天（以日期算，註冊當天是第 0 天，第 7、第 13 天整天都算）至少有一筆 booking_page_viewed 事件（events 表）。
- retention_pct＝retained_users ÷ cohort_users × 100，四捨五入到小數一位。

輸出欄位（照這個順序與名稱）：cohort_users, retained_users, retention_pct
（一列）

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
