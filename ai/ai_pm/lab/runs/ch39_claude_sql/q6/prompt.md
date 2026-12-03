你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：海外同事訂的會議，有多少比例落在他自己當地的非上班時間？依時區分開看。

定義：
- 海外使用者：users.office_tz 不是 'Asia/Taipei' 的使用者。資料用 bookings 表（基準期全部預約，含後來取消或被釋放的）與 users 表，看預約人（bookings.user_id）的 office_tz。
- bookings.start_ts 是台北時間（UTC+8，台灣沒有夏令時間）。換成預約人當地時間時，要用該時區在會議開始那一刻實際的 UTC 偏移；有夏令時間的地區，夏令時間期間要算進去。
- 上班時間：當地時間 09:00（含）到 18:00（不含）之間開始。其他都算非上班時間。
- off_hours_pct＝off_hours ÷ bookings × 100，四捨五入到小數一位。

輸出欄位（照這個順序與名稱）：office_tz, bookings, off_hours, off_hours_pct
排序：office_tz。

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
