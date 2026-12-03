你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：試點期間，用一句話功能訂的會議，變成幽靈預約的比例是不是比用表單訂的高？control 組也一起列出來對照。

定義：
- 範圍：試點期（2027-01-04～2027-01-29）參加試點的租戶建立的預約；組別看 pilot_assignments.arm，建立方式看 created_via（'form' 或 'nl'）。
- not_cancelled：沒有被取消的預約數。released：其中沒報到、開始後被系統釋放的預約數。
- ghost_pct＝released ÷ not_cancelled × 100，四捨五入到小數一位。
- 事件 props 的欄位：booking_created 有 booking_id、created_via；booking_cancelled、checkin_recorded、no_show_released 都有 booking_id。

輸出欄位（照這個順序與名稱）：arm, created_via, not_cancelled, released, ghost_pct
排序：arm、created_via。

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
