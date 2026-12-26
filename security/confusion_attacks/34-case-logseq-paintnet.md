# Ch 34 — 案例：Logseq runCli 與 Paint.NET /setenv

> **目標**：用兩個公開案例的事後剖析，把 Ch 31–33 的環節落到真實 app 上：一個 allowlist 為何擋不住（命令與參數被串成單一 shell 字串）、一個命令列模板為何讓 URL 設定了危險環境變數——重點在成因與修補，不在重現。

> **本章定位**：事後剖析（post-mortem）導讀。這兩個案例已公開揭露；本章講**根因 → 為何能繞過 → 怎麼修 → 偵測訊號**，不提供可運作鏈。完整技術細節見 [DEVCORE：Protocol Handler 攻擊面](https://devco.re/blog/2026/12/16/protocol-handler-attack-surface-one-idea-10-plus-rces/)（本章內容基於其公開敘述整理，未自行重現）。

## 為什麼看這兩個案例？

它們各自展示一個防守方最該記住的教訓：

- **Logseq `runCli`**：示範「allowlist 擋命令名，卻擋不住參數」——因為命令與參數被拼成單一字串交給 shell。這是 [Ch 1](./01-confusion-overview.md) 「資料與控制混用」在 IPC 層的經典形狀。
- **Paint.NET `/setenv`**：示範「命令列模板讓 URL 能設定環境變數」——一個看似無害的開關，間接改變了程式載入行為。這接 [Ch 32](./32-percent1-argument-injection.md) 的參數注入。

## 案例一：Logseq runCli — allowlist 擋得了名字，擋不了參數

**背景**：Logseq 是 Electron 筆記 app，註冊了 `logseq://` scheme，並提供一個透過 quick-capture 插入內容的流程。其 renderer 到 main 的 IPC 裡有個 `runCli`，允許執行一組白名單內的命令。

**根因（公開敘述整理）**：
1. 內容插入路徑的 DOMPurify 設定允許了 `iframe` 與未知協定，加上 Electron 的 `file://` [origin collapse](./33-electron-trust-model.md)，使得一個本機頁面能跨到 top window 執行 JS（XSS）。
2. `runCli` 對命令名做了 allowlist（像 `git`、`pandoc`、`grep` 等）。但實作把「命令」與「參數」**串成一個字串**交給帶 `shell:true` 的行程啟動——

```text
   allowlist 檢查的是：command ∈ {git, pandoc, grep, ...}   ← 只看名字
   實際執行的是：   spawn(command + " " + args, {shell:true})  ← 名字+參數一起進 shell
```

於是 allowlist 檢查的對象（命令名）和實際被 shell 解讀的對象（整串命令列）**不是同一個東西**——這就是分歧。允許的命令名後面，參數透過 shell 語法能做的事遠超 allowlist 的意圖。

**影響等級**：XSS 在設定寬鬆的 Electron 中 → 經 `runCli` → **本機命令執行**。

**怎麼修**：
- **不要 `shell:true`**：用陣列參數形式 `spawn(cmd, [arg1, arg2], {shell:false})`，讓參數不經 shell 解讀——這直接消除「參數被當 shell 語法」的分歧。
- **allowlist 要涵蓋參數**：不只驗命令名，也要驗/限制允許的參數形狀。
- **修 XSS 入口**：收緊 DOMPurify（禁 `iframe`、未知協定），見 [Ch 30](./30-dompurify-bypass-defense.md)。
- **Electron 基線**：contextIsolation、最小 IPC 暴露（[Ch 33](./33-electron-trust-model.md)）。

**偵測訊號**：原始碼裡 `spawn`/`exec` 帶 `shell:true` 且輸入含外部來源；allowlist 只比對命令名卻把參數一起拼進執行字串。

這個訊號可以做成一條可跑的原始碼掃描規則：

```python
import re
def scan(text):
    hits = []
    for i, ln in enumerate(text.splitlines(), 1):
        if re.search(r'\b(spawn|exec|execFile)\b', ln) and re.search(r'shell\s*:\s*true', ln):
            hits.append(i)
    return hits
```

對一份同時含危險寫法 `spawn(cmd + ' ' + args, {shell:true})` 與安全寫法 `spawn(cmd, args, {shell:false})` 的 `ipc.js`，**實際輸出**是 `shell:true at lines [3]`——精準指到危險那行、放過陣列參數的安全那行。把它放進 CI 的 lint，任何人新增 `shell:true` 都會被擋下。注意這是行內啟發式；跨多行的 `spawn(...\n  {shell:true})` 要用 AST 工具（如 ESLint 自訂規則）才抓得全。

## 案例二：Paint.NET /setenv — URL 設定了環境變數

**背景**：Paint.NET 註冊了 `paintdotnet:` scheme。喚起時，scheme 前綴被去掉，剩下的字串進入命令列解析。

**根因（公開敘述整理）**：命令列解析支援一個 `/setenv` 開關，能設定環境變數。透過 URL 控制到這個開關，就能設定像 `SystemRoot` 這類會影響 DLL 搜尋/載入的環境變數，指向攻擊者可控位置（研究中提到 UNC 路徑）。於是「開啟一個圖檔」的 URL，間接改變了程式去哪裡載入程式庫。

**影響等級**：經由被竄改的環境變數影響載入行為 → 最嚴重可達 **RCE**。

**怎麼修**：
- **URL 解析後不要當成通用命令列**：只接受預期的「要開啟的檔案路徑」語意，白名單允許的開關，拒絕 `/setenv` 這類控制性參數。
- **命令列模板正確引用、結構化解析**（[Ch 32](./32-percent1-argument-injection.md)）。
- **對載入相關環境變數（`SystemRoot`、`PATH`、DLL 搜尋路徑）採固定/受信任值**，不受 URL 影響；考慮安全 DLL 載入（固定搜尋順序）。

**偵測訊號**：scheme handler 把去前綴後的字串整段丟進通用命令列解析；命令列支援會改變載入/執行環境的開關。

## 兩案的共同教訓

```text
   Logseq：  檢查的對象(命令名)  ≠  實際被解讀的對象(整串 shell 命令列)
   Paint.NET：預期的語意(開檔路徑) ≠ 實際解析的語意(通用命令列含 /setenv)
                         │
            都是「驗證/預期」與「實際使用」基於不同的解讀
```

防守通則：**讓「你驗證的那個東西」和「實際被危險元件使用的那個東西」是同一個**——不要在中間夾一層會重新解讀的 shell 或通用命令列解析。

## 踩雷集錦

1. **allowlist 只驗命令名**：若參數和命令一起進 shell，allowlist 的對象和實際執行的對象就分歧了。
2. **用 `shell:true` 圖方便**：它把整串交給 shell 重新解讀，是「參數注入」的溫床；用陣列參數 + `shell:false`。
3. **把 scheme 剩餘字串當通用命令列**：應只取具名語意（要開的檔），白名單開關。
4. **讓外部輸入影響載入相關環境變數**：`SystemRoot`/`PATH`/DLL 路徑被污染可改變載入行為。

## 本章重點整理

- Logseq：allowlist 驗命令名、但命令+參數一起進 `shell:true`，驗證對象與執行對象分歧 → 改用陣列參數 + `shell:false`。
- Paint.NET：URL 剩餘字串當通用命令列、`/setenv` 可改環境變數影響載入 → 只取開檔語意、白名單開關、固定載入環境。
- 共同教訓：驗證的東西要等於實際被危險元件使用的東西，中間別夾會重新解讀的層。

## 自我檢核

- [ ] 能說出 Logseq 案例裡「被 allowlist 檢查的對象」與「被 shell 實際解讀的對象」為何不同
- [ ] 解釋 `shell:true` → `shell:false` + 陣列參數為什麼能消除該分歧
- [ ] 說得出 Paint.NET 案例中「預期語意」與「實際解析語意」的落差
- [ ] 能把兩案歸納成同一條防守通則

## 延伸閱讀

- **[Protocol Handler 攻擊面（DEVCORE）](https://devco.re/blog/2026/12/16/protocol-handler-attack-surface-one-idea-10-plus-rces/)** — maple / Shaolin
  - **讀哪裡**：Logseq（`runCli`、`shell:true`）與 Paint.NET（`/setenv`、UNC）兩節的完整技術細節
  - **和本章的關聯**：本章是這兩節的防禦面事後剖析；攻擊細節讀原文
- **[Node.js child_process 文件 — spawn 的 shell 選項](https://nodejs.org/api/child_process.html)**
  - **讀哪裡**：`shell` 選項與參數陣列的說明，以及為何陣列形式更安全
  - **和本章的關聯**：Logseq 修補的直接依據
- **[Microsoft — Dynamic-Link Library Security（安全 DLL 載入）](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-security)**
  - **讀哪裡**：固定搜尋順序、`SetDllDirectory` 等
  - **和本章的關聯**：Paint.NET 案例中「固定載入環境」的做法來源

Part 6 的最後一章，把鏡頭拉回檔案本身：同一個位元組串，副檔名、magic byte、內容嗅探三方對「這是什麼檔」的認知不一致。

→ [Ch 35 檔案類型與副檔名混淆（polyglot）](./35-file-type-extension-confusion.md)
