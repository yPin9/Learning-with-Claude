你是預約系統 PM 的資料助手。這個目錄裡的 schema.md 是 SQLite 資料庫 events.db 的表結構說明；你看不到資料庫本身，也不能執行 SQL。先讀 schema.md，再寫一支 SQLite（3.51）查詢回答下面的問題。

問題：2026 年 11 月，手機和桌機的預約漏斗各長什麼樣子？

定義：
- 以 session 計（events.props 的 session_id）。漏斗四步依序是 booking_page_viewed（進預約頁）、room_filter_used（用篩選）、booking_form_submitted（送出表單）、booking_created（預約成立）。
- 只算 11 月有進預約頁的 session：這個 session 的 booking_page_viewed 發生在 2026-11-01 到 2026-11-30（台北時間，整天都算）。session 的裝置看 booking_page_viewed 的 props.device（mobile 或 web）。
- 每一步的 session 數＝上面那些 session 中，有發生該事件的 session 數（不管順序、不管發生幾次）。
- pct_of_step1＝該步 session 數 ÷ 同裝置第 1 步的 session 數 × 100，四捨五入到小數一位。

輸出欄位（照這個順序與名稱）：device, step, event_name, sessions, pct_of_step1
排序：device、step。兩種裝置都要列出四步，沒有就填 0。

回覆格式：一個 ```sql 程式碼區塊，裡面只有這一支查詢（可以用 WITH）；區塊之後用條列寫你做的假設（最多 5 點）。
