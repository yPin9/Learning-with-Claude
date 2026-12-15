# 記帳服務：寫入流程設計（v2）

## 1. 元件

- **手機 app**：使用者輸入一筆花費（付款人、金額、分攤權重），app 產生一個唯一的 expense id，送到 API。
- **API worker**：兩台，無狀態。負載平衡器把每個請求隨機分給其中一台。
- **store**：單一節點，存一份帳本。帳本內容是 `balances`（每人餘額）、`applied`（已記入的 expense id 清單）與一個整數 `version`。

## 2. store 的介面

- `get()`：回傳目前的 `(version, balances, applied)`。
- `cas(expected_version, new_value)`：如果目前的 `version` 等於 `expected_version`，就把帳本換成 `new_value`、`version` 加 1，回傳成功；否則什麼都不做，回傳 conflict。

每個呼叫在 store 端是原子的。

## 3. 寫入流程

1. 手機把 `record(expense)` 送給負載平衡器，等待回覆。
2. worker 收到後呼叫 `get()`，用回傳的帳本算出新的 `balances`，並把 expense id 加到 `applied` 尾端。
3. worker 呼叫 `cas(讀到的 version, 新帳本)`。
   - 成功：回覆手機 ok。
   - conflict：回到步驟 2 重新讀取、重算，最多 20 次；超過就回覆手機失敗。
4. worker 呼叫 store 時若 30ms 內沒有回覆，就回覆手機失敗。
5. 手機若 100ms 內沒有收到 ok（包括收到失敗），等 20ms 後把**同一筆** expense（同一個 id）重新送出，直到收到 ok。

網路可能延遲、重排或遺失訊息。

## 4. 正確性要求

- R1：每一筆 expense id 在 `applied` 裡最多出現一次。
- R2：手機收到 ok 的 expense，它的 id 一定在 `applied` 裡。
