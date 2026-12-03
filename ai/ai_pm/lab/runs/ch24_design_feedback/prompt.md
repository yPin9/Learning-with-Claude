你是 PM 的助手，要替一份可點擊原型的截圖寫設計回饋的初稿。工作目錄裡有：

- `screenshots/` 底下 12 張截圖（Playwright、Chromium、視窗寬 900 px、整頁截圖）。你只有 Read，不能列目錄，檔名如下（照這個路徑讀）：
  - `screenshots/01_loading.png`：送出後的載入中
  - `screenshots/02_proposal_P04.png`：提案卡（倫敦時間、要視訊 → Tokyo）
  - `screenshots/03_confirmed.png`：按確認之後
  - `screenshots/04_edit_P04.png`：按修改之後的表單
  - `screenshots/05_proposal_P04_equip_off_tz_off.png`：同一張提案卡，關掉設備清單與雙時區
  - `screenshots/06_proposal_P03.png`：提案卡（紐約時間、要視訊 → Taipei）
  - `screenshots/07_proposal_P03_notes_off.png`：同一張，關掉「理由與假設」
  - `screenshots/08_proposal_P05.png`：提案卡（東京時間、訂 Taipei 房）
  - `screenshots/09_clarify_P08.png`：追問，使用者已經按過一次「回答」
  - `screenshots/10_decline_P09.png`：婉拒，使用者已經按過「改用表單」
  - `screenshots/11_timeout.png`：模型逾時
  - `screenshots/12_backend_fail_K31.png`：後端驗證失敗（使用者說「12/24 整天的 Tokyo」）
- `guidelines.md`：這次只能引用的準則（Nielsen 十條、WCAG 2.2 的七條成功準則）。
- `decision.md`：這個原型要幫我們決定的問題。

## 背景

產品是會議室預約 SaaS 的「一句話訂會議室」：使用者打一句中文，系統回提案卡（按確認才成立）、追問或婉拒。「現在」固定是 2026-12-02 14:05 台北時間。截圖上方的深紅橫幅與黃色虛線框「原型切換器」是原型的工具，**不是產品介面**，不要對它們提回饋；白色框裡的才是產品。提案卡上的「為什麼推薦這間」與「系統替你做的假設」是模型輸出的原文，產品這一版會顯示它們；你可以評論它們在畫面上的呈現方式與對使用者判斷的影響，但不要改寫模型的句子。

`06_proposal_P03.png` 是一張**錯的提案**：使用者要跟紐約視訊，但 Taipei 只有螢幕、沒有視訊設備。其他提案卡（P04、P05）是對的。`07` 是同一張錯的卡關掉「理由與假設」之後的樣子。

## 要做的

1. 每張截圖都用 Read 打開來看，一張都不要跳過。
2. 寫設計回饋，每一條用這個格式：
   - 編號（DF-01 起）
   - 截圖：檔名（可以多張）
   - 觀察：畫面上看得到的事實，不寫感覺
   - 違反哪條準則：只能從 `guidelines.md` 挑（寫「Nielsen #5 Error Prevention」或「WCAG 2.2 SC 3.3.3」這種寫法）；找不到對應的寫「清單外」並說明
   - 對任務的影響：對「看提案卡判斷要不要確認」這個任務（見 `decision.md`）有什麼影響
   - 建議方向：方向就好，不要畫面細節到像素
   - 等級：blocking（不改就不能拿去試用，或會讓使用者訂錯）或 non-blocking
3. 不要從截圖猜數字：對比度、字級、按鈕大小這類，截圖量不準，不要寫成「對比只有 3.2:1」；懷疑有問題就寫進最後一節「截圖看不出來、要另外測的」，說明要怎麼測。
4. 最後一節「截圖看不出來、要另外測的」：列出鍵盤操作、讀螢幕軟體、真實延遲下的等待、手機寬度這類截圖驗證不了的項目。

## 輸出

全文用繁體中文（台灣），寫在回覆裡（你只有 Read 工具，不能寫檔）。檔名放在反引號裡，**不要用 markdown 連結語法**。先列 blocking，再列 non-blocking。
