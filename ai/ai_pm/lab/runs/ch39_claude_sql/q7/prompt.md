你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：基準期裡，從進預約頁到預約成立通常要花多久？手機和桌機差多少？

定義：
- 資料用 events 表，以 session 計（props 的 session_id）。只看同一個 session 裡既有 booking_page_viewed、又有 booking_created 的 session。
- 每個 session 的耗時＝該 session 第一筆 booking_created 的 ts 減第一次 booking_page_viewed 的 ts，單位是秒。
- 裝置看該 session 的 booking_page_viewed 的 props.device（mobile 或 web）；另外加一列 device = 'all' 是全部 session 合在一起。
- 中位數：耗時由小到大排序，奇數筆取正中間那筆，偶數筆取中間兩筆的平均。median_seconds 四捨五入到小數一位。

輸出欄位（照這個順序與名稱）：device, sessions, median_seconds
排序：device（all、mobile、web）。

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
