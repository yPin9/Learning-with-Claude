# Ch 31 — Protocol handler 攻擊面：URL scheme 到本機 app

> **目標**：理解「瀏覽器透過自訂 URL scheme（`xxx://`）喚起本機桌面 app」這條路徑為什麼是一個常被忽略的輸入邊界，被喚起的 app 收到的 URL 其實是攻擊者可控輸入，以及怎麼在註冊、解析、處理三端把它收緊。

> **本章定位**：導讀 + 偵測/修補。本章與 Ch 32–34 討論的桌面 app 問題多為已公開、已修補的案例；依本課[邊界原則](./README.md#這門課的邊界請先讀)，採**機制 + 偵測/修補 + 指向公開研究**，不在 lab 重現可運作鏈。主要參考 [DEVCORE：Protocol Handler 攻擊面](https://devco.re/blog/2026/12/16/protocol-handler-attack-surface-one-idea-10-plus-rces/)。

## 為什麼需要這個？

你裝一個桌面 app（筆記、通訊、音樂…），它常會註冊一個自訂 URL scheme，例如 `slack://`、`vscode://`、`obsidian://`。這樣網頁上一個連結就能把 app 叫起來、順便傳參數。方便，但也代表：**任何網頁都能對你本機的這個 app 送一段它控制的輸入**。這個輸入邊界很容易被 app 作者當成「反正是自己人叫的」而疏於驗證——這正是一整類桌面 RCE 的共同起點。

## 先建立直覺

```text
   惡意網頁
      │  location = "someapp://...攻擊者控制的字串..."
      ▼
   瀏覽器：跳出「要開啟 SomeApp 嗎？」 ← 唯一的人為關卡
      │ 使用者按「開啟」
      ▼
   作業系統依註冊表/桌面項，用註冊的命令列把 URL 交給 app
      │
      ▼
   SomeApp 收到整段 URL 當輸入 ── 它信任這段輸入嗎？
```

關鍵認知：**URL scheme 把「遠端網頁可控的字串」接到「本機 app 的輸入」**。中間只有一個「要開啟嗎」的提示當人為關卡。對 app 來說，這段輸入和來自網路的任何不可信輸入沒有兩樣——但很多 app 沒這樣對待它。

## 核心機制：三個可出錯的環節

一段 `app://...` 從網頁到被 app 處理，經過三個各自可能出錯的環節：

1. **註冊與喚起（OS 層）**：OS 依註冊的命令列模板把 URL 塞進去交給 app。模板怎麼寫、URL 有沒有被正確編碼，決定了「參數注入」這類問題（[Ch 32](./32-percent1-argument-injection.md)）。
2. **app 的 URL 解析**：app 把 URL 拆成命令／參數。拆法若和 app 作者預期不同（例如把 URL 文字直接串進某個會被 eval 的字串），就是解析歧義。
3. **app 對解析結果的信任**：app 把解析出的東西拿去做危險動作（載入外掛、執行命令、讀寫檔案），卻沒驗證它來自不可信來源。

Part 6 的每一章對應其中一環。本章先把整個攻擊面與其信任模型講清楚。

## 影響等級

被利用後的影響視 app 而定，從**資訊洩漏**（讀本機檔案）、**XSS/程式邏輯濫用**，到最嚴重的**遠端程式碼執行（RCE）**——因為被喚起的是本機 app，一旦能讓它執行任意動作，就是本機 RCE。觸發門檻通常是「使用者在網頁的提示按了開啟」，屬於 1-click。

## 怎麼偵測（防守／稽核視角）

1. **盤點已註冊的 scheme**：在你負責的環境列出所有自訂 URL scheme 與其對應的命令列模板。Windows 可用工具（如 URLProtocolView）或查註冊表 `HKCR`；macOS 查 `LaunchServices`；Linux 看 `.desktop` 的 `MimeType`/`Exec`。
2. **檢查命令列模板**：模板裡 URL 參數（Windows 的 `%1`）是否被引號正確包住、是否可能被拆成多個參數（→ Ch 32）。
3. **審 app 的 URL 處理碼**：URL 文字有沒有被直接串進命令、eval、檔案路徑、外掛載入；有沒有把它當不可信輸入驗證。
4. **程序啟動監控**：用 Process Monitor 之類觀察「瀏覽器 → app」喚起時實際傳入的命令列，確認沒有非預期參數。

> 這四點在後面章節都有可跑的具體工具把它落地：命令列模板的引用檢查器（[Ch 32](./32-percent1-argument-injection.md)）、Electron 信任模型稽核器（[Ch 33](./33-electron-trust-model.md)）、`shell:true` 原始碼掃描（[Ch 34](./34-case-logseq-paintnet.md)）。本章先把「要盤點什麼」講清楚，後面給「怎麼自動盤點」。

## 怎麼修（給 app 作者 / 部署方）

- **把 URL 當不可信輸入**：解析後嚴格驗證 scheme、路徑、參數；白名單允許的動作，拒絕未知的。
- **命令列模板正確引用 `%1`**，避免參數注入（細節見 [Ch 32](./32-percent1-argument-injection.md)）。
- **不要把 URL 文字直接串進會被執行/eval 的字串**；用結構化解析（`new URL()`）後取具名欄位，而非字串拼接。
- **危險動作要二次確認**：載入外掛、執行本機命令這類，不應由一個 URL 靜默觸發。
- **縱深**：Electron app 另見 [Ch 33](./33-electron-trust-model.md) 的 contextIsolation/sandbox 設定。

## 對比與取捨

| 設計 | 好處 | 風險 |
|---|---|---|
| 註冊 URL scheme 深度連結 | 網頁一鍵喚起、體驗好 | 把遠端可控輸入接到本機 app |
| 完全不註冊 scheme | 無此攻擊面 | 失去深度連結便利 |
| 註冊但嚴格驗證 + 結構化解析 | 保留便利、守住邊界 | 需要紀律與測試 |

## 踩雷集錦

1. **以為「是使用者自己按開啟的」就安全**：使用者只是同意開啟 app，不代表同意 app 執行 URL 裡夾帶的任意動作。
2. **用字串拼接處理 URL**：把 URL 文字串進命令或 eval 是最常見的根因；要用結構化解析取具名欄位。
3. **忘了 URL scheme 也是攻擊面**：團隊常只防 HTTP 輸入，卻忘了自家 app 註冊的 scheme 同樣是不可信輸入入口。
4. **命令列模板沒把 `%1` 引好**：直接導致參數注入（Ch 32）。

## 本章重點整理

- 自訂 URL scheme 把遠端網頁可控字串接到本機 app 的輸入，中間只有一個「開啟嗎」提示。
- 三個可出錯環節：OS 喚起（命令列模板）、app URL 解析、app 對結果的信任。
- 偵測靠盤點 scheme + 審模板 + 審處理碼 + 程序監控；修補靠「把 URL 當不可信輸入 + 結構化解析 + 危險動作二次確認」。

## 自我檢核

- [ ] 能解釋為什麼 URL scheme 收到的輸入等同不可信網路輸入
- [ ] 說得出一段 `app://` 從網頁到被處理會經過的三個環節
- [ ] 知道怎麼盤點本機已註冊的 scheme 與其命令列模板
- [ ] 能說出「把 URL 當不可信輸入」具體要做哪些驗證

## 延伸閱讀

- **[Protocol Handler 攻擊面：一個想法，10+ 個 RCE（DEVCORE）](https://devco.re/blog/2026/12/16/protocol-handler-attack-surface-one-idea-10-plus-rces/)** — maple / Shaolin（DEVCORE）
  - **這篇說什麼**：Part 6 的主軸來源，示範同一個攻擊面如何橫掃多個桌面 app
  - **讀哪裡**：開頭對「攻擊面選擇」與喚起模型的說明，對應本章；各 app 細節對應 Ch 32–34
  - **為什麼值得讀**：它就是「一個想法打一排目標」的範例，也是防守方該知道的攻擊面清單
- **[Chromium — External Protocol Handling / issue 785809](https://www.chromium.org/)**
  - **讀哪裡**：瀏覽器在把 URL 交給外部 handler 前做的百分比編碼處理
  - **和本章的關聯**：解釋 Ch 32 為何現代瀏覽器擋掉了一部分參數注入，以及哪些路徑（如直接 Win+R）不經過它
- **[OWASP — Deep Linking / Custom URL Scheme 風險（行動與桌面）](https://owasp.org/)**
  - **讀哪裡**：自訂 scheme 的輸入驗證建議
  - **前提**：讀完本章再對照，理解為何「結構化解析」是關鍵

下一章看第一個環節的具體問題：OS 用命令列模板喚起 app 時，URL 裡的引號如何被拆成額外的命令列參數。

→ [Ch 32 %1 替換與參數注入（Electron／Chromium）](./32-percent1-argument-injection.md)
