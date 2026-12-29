# 排程板 v1 的 13 個已知問題

先自己找。這份表給 Final 的稽核對照，以及各章作者查編號。每一條都能用 `node tools/repro.ts <編號>` 重現，修正版在 `answers/fixed/`。

| 編號 | 使用者看到的 | 根本原因 | 檔案 | 章 |
|---|---|---|---|---|
| FE-01 | 連按兩次「後一天」，出現別天的預約 | 沒有取消舊請求，後到的覆蓋先到的 | `useBookings.ts` | 25 |
| FE-02 | 搜尋結果晚一拍 | 算得出來的值存成 state，再用 effect 同步 | `useVisibleRooms.ts` | 16、17 |
| FE-03 | 取消一筆後，備註跑到別筆 | 用陣列索引當 key | `MyList.tsx` | 13、15 |
| FE-04 | 房間多時，打字卡頓 | 一個什麼都裝的 Context | `BoardContext.tsx`、`Board.tsx`、`Row.tsx`、`Slot.tsx` | 18、39 |
| FE-05 | 某些日期一打開就壞 | 回應直接斷言成 `Booking[]`，沒有檢查 | `api.ts` | 10 |
| FE-06 | 一筆壞資料讓整頁空白 | 沒有錯誤邊界 | `App.tsx` | 29 |
| FE-07 | 重新整理就回到今天，網址不能分享 | 日期只存在元件 state | `useDate.ts` | 16、27 |
| FE-08 | 按兩下送出，訂到了卻說失敗；錯誤只有代碼 | 送出中沒有擋第二次，錯誤內容被丟掉 | `BookingForm.tsx` | 21 |
| FE-09 | 開久了越來越慢；換到第 6 天，讀取和送出都停擺 | effect 沒有清理，每換一天多一條連線 | `useLive.ts` | 17、30 |
| FE-10 | 首頁多下載用不到的程式 | 報表用靜態 import | `ReportButton.tsx` | 35 |
| FE-11 | 不用滑鼠就選不到時段 | 可以按的 `<div>` | `Slot.tsx` | 22 |
| FE-12 | 在美洲打開，日期少一天 | 沒有時區的日期用 UTC 解析、用當地時區顯示 | `format.ts` | 24 |
| FE-13 | 標題換了，格子還是前一天的預約 | 沒有記下資料屬於哪一天，也沒有讀取中的狀態 | `useBookings.ts`、`BoardContext.tsx`、`Board.tsx` | 26、28 |
