你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：試點的 treatment 組（有一句話功能）預約轉換率的進步，扣掉 control 組也有的變化之後還剩多少？

定義：
- 只看參加試點的租戶（pilot_assignments 的 20 家），組別看 pilot_assignments.arm。基準期也只算這 20 家。
- 基準期（pre）用 events 表；試點期（pilot）用 pilot_events 表。
- 轉換率以 session 計（props 的 session_id）：有 booking_page_viewed 的 session 中，也有 booking_created 的比例。
- pre_pct、pilot_pct＝轉換率 × 100，四捨五入到小數一位；change_pp＝pilot 轉換率 − pre 轉換率（百分點，用未四捨五入的值相減，再四捨五入到小數一位）。
- 差中差：另外輸出一列 arm = 'did'，只填 change_pp＝treatment 的 change_pp − control 的 change_pp（同樣用未四捨五入的值），其他欄位留 NULL。

輸出欄位（照這個順序與名稱）：arm, pre_sessions, pre_converted, pre_pct, pilot_sessions, pilot_converted, pilot_pct, change_pp
排序：control、treatment、did。

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
