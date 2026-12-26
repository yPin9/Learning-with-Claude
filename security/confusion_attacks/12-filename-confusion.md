# Ch 12 — Filename Confusion：r->filename 當 URL 還是路徑

> **目標**：理解 httpd 的 `r->filename` 欄位為何會被某些模組當成「還帶 URL 語法的字串」而非乾淨的檔案系統路徑，這種型別錯位會造成什麼影響等級，以及怎麼稽核與修補。

> **本章定位**：導讀 + 偵測/修補。成因原理與防禦講清楚，完整攻擊技術細節指向 [Orange Tsai 的原始研究](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)，不在 lab 重現可運作鏈。涉及的 CVE：CVE-2024-38474、CVE-2024-38475，已於 httpd 2.4.60 修補。

## 為什麼需要這個？

[Ch 11](./11-httpd-request-rec-pipeline.md) 說過，`r->filename` 的名字暗示它是「對應到的檔案系統路徑」。多數模組也這樣用。問題是：**mod_rewrite 等模組把它當成 URL 來處理**——會在 `?` 處截斷、會期待它還需要再解碼。同一個欄位，兩種型別假設，這就是 Filename Confusion。

## 先建立直覺

想像一張表單欄位上寫「地址」。郵差（檔案系統）把整欄當成一個完整地址去送信；但某個承辦員（mod_rewrite）看到地址裡有個 `?`，自作主張把 `?` 後面當成「備註」整段剪掉，再把剪短的地址交給郵差。於是：

```text
   你在「地址」欄填：  台北市A路/B段?其實是C
                              │
        承辦員(mod_rewrite)：看到 ? → 剪掉後半 → 「台北市A路/B段」
                              │
        郵差(開檔)：    照「台北市A路/B段」去送
                              │
   負責審核的警衛(存取控制)：  他看的是「原始整串」，覺得這是要寄到 C 的，放行
```

警衛（存取控制模組）依**原始字串**判斷該不該放行，郵差（開檔）依**被剪短的字串**實際動作——兩者看的不是同一個目標。這就是 Filename Confusion 的影響來源。

## 核心機制：截斷與型別錯位

`modules/mappers/mod_rewrite.c` 裡有個函式 `splitout_queryargs()`，它把 rewrite 結果當 URL，在未編碼的 `?` 處切開、把後半當 query string。於是一個把使用者輸入放進替換式的 `RewriteRule`，遇到輸入裡藏著編碼過的 `?`（`%3F`），最終落到檔案系統的路徑會和規則作者預期的不同。

兩種影響形狀（**以下是偵測時要辨認的樣態，不是攻擊步驟**）：

- **路徑截斷**：規則本想在使用者輸入後面接一段固定後綴（例如 `/profile.yml`），但輸入裡的 `%3F` 讓後綴被當成 query 剪掉，實際開到的是使用者指定的檔案。影響等級：**非預期檔案讀取**。
- **存取控制與實際開檔不一致**：`<Files "admin.php">` 這類規則比對的是 `r->filename`（檔案系統視角），而被混淆的請求能讓「授權檢查看到的名字」與「下游（如 PHP-FPM）實際執行的名字」分岔。影響等級：**存取控制繞過**。

> **關鍵分界**：`<Files>` 比對 `r->filename`、`<Location>` 比對 `r->uri`。這兩個欄位在被混淆的輸入下會分岔——這既是漏洞根源，也是你修補時的槓桿（見下）。

## 怎麼偵測

1. **設定稽核**：抓出「把使用者可控輸入放進 `RewriteRule` 替換式」且「後面接固定路徑後綴」的規則。這種形狀最容易中截斷。
2. **log 比對**：開 `LogLevel rewrite:trace3`（見 [Ch 11](./11-httpd-request-rec-pipeline.md)），在 access log 與 rewrite trace 之間比對「請求的 URI」與「最終 filename」。若兩者對應關係出現 `%3F`/`%2F` 造成的落差，就是訊號。
3. **差分檢查**：對同一條路由，分別用「URL 視角」和「檔案系統視角」解析，看是否指向同一個資源。這正是本課 differ.py 的用法——把它做成一條 CI 檢查。

### 實際偵測：靜態稽核規則（CA-01 / CA-04）

[Ch 16](./16-case-apache-chain.md) 的 `httpd_confusion_audit.py` 把這兩個樣態編成可跑的規則，不連線就能對設定檔掃出來：

- **CA-01**：抓 `RewriteRule` 替換式裡「含反向引用 `$1`…且尾端接固定後綴」的規則——截斷風險的體質。對應的核心比對是 `re.search(r'\$\d', subst) and re.search(r'\.\w+\s*$|/[^/$]+\s*$', subst)`。
- **CA-04**：抓用 `<Files "*.php">`／`<FilesMatch>` 做**授權**（區塊內有 `Require`／`AuthType` 而非 `SetHandler`）的區塊——授權視角與 FPM 執行視角易分岔。

在 Ch 16 的 `sample-vuln.conf` 上，CA-01 命中第 15 行（`$1/profile.yml`）、CA-04 命中第 17 行（`<Files "admin.php">`）。要注意 CA-01 是**啟發式、會過報**：若捕捉群是 `[0-9]+` 這種純數字，編碼過的 `?` 進不來，人工可降級——工具負責不漏，人負責不誤判。

## 怎麼修

- **升級到 httpd 2.4.60 以上**：這批 Filename Confusion 的直接修補。先做這個。
- **用 `<Location>` 而非 `<Files>` 做 URL 層的存取控制**：讓授權判斷和路由在同一個（URL）視角，減少與檔案系統視角的分岔。需要檔案系統層控制時，兩者都設、採「預設拒絕」。
- **不要把未正規化的使用者輸入直接接進 `RewriteRule` 替換式**；若必須，先嚴格白名單允許的字元（禁掉 `%`, `?`, `/` 的編碼變體）。
- **縱深**：在應用層再驗一次「我即將開的這個檔，是不是授權允許的那個」，不要信任伺服器層已經把關。

## 對比與取捨

| 做法 | 擋得住 Filename Confusion 嗎 | 代價 |
|---|---|---|
| 只升級 2.4.60 | 擋住這批已知 CVE | 未來新變體仍靠設計 |
| `<Location>` + 預設拒絕 | 大幅降低 URL/FS 視角分岔 | 要重審既有 `<Files>` 規則 |
| 應用層二次驗證 | 縱深，擋未知變體 | 需要改應用程式 |

單靠升級是「補洞」；真正的防禦是讓授權與開檔基於**同一個正規化後的資源識別**。

## 踩雷集錦

1. **以為升級就一勞永逸**：升級修掉已知 CVE，但「把使用者輸入放進 rewrite 替換式」這個危險形狀還在，換個版本可能冒出新變體。
2. **用 `<Files>` 保護 `.php`**：這是原始研究點名的典型脆弱樣態，因為 PHP 的執行走 `r->filename`／下游 FPM，和 `<Files>` 的比對容易分岔。
3. **只在伺服器層把關**：伺服器層的授權和應用層看到的資源可能不是同一個，少了應用層二次驗證就少了縱深。

## 本章重點整理

- `r->filename` 被 mod_rewrite 當 URL（會在 `?` 截斷），被開檔當路徑——型別錯位是 Filename Confusion 的根。
- 影響等級：非預期檔案讀取、存取控制繞過。
- 偵測靠設定稽核 + rewrite trace/access log 比對 + 差分檢查；修補靠升級 2.4.60 + `<Location>` 預設拒絕 + 應用層二次驗證。

## 自我檢核

- [ ] 能解釋「為什麼同一個 `r->filename` 會被兩個模組理解成不同東西」
- [ ] 說得出 `<Files>` 與 `<Location>` 比對欄位的差異如何被用來分岔授權與開檔
- [ ] 能寫出一條稽核規則，抓出「使用者輸入進 RewriteRule 替換式」的危險設定
- [ ] 知道為何「只升級」不等於「設計上安全」

## 延伸閱讀

- **[Confusion Attacks（DEVCORE）](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai
  - **讀哪裡**：「Filename Confusion」一節（含 `splitout_queryargs` 與 `<Files>` 繞過的完整技術細節）
  - **和本章的關聯**：本章的機制與偵測是這節的防禦面整理；攻擊細節請讀原文
- **[CVE-2024-38475（Apache 官方 advisory）](https://httpd.apache.org/security/vulnerabilities_24.html)**
  - **讀哪裡**：2.4.60 條目下 mod_rewrite 相關的 CVE 描述與修補版本
  - **為什麼值得讀**：確認受影響版本與官方修補邊界，是你排修補優先序的依據
- **[mod_rewrite 官方文件](https://httpd.apache.org/docs/2.4/mod/mod_rewrite.html)** 與 **[`<Files>` / `<Location>`（core 文件）](https://httpd.apache.org/docs/2.4/mod/core.html)**
  - **讀哪裡**：`<Files>` 與 `<Location>` 各比對什麼的說明
  - **前提**：讀完本章再去對照，會知道為什麼這個差異是安全關鍵

下一章看 `r->filename` 的另一面：當 rewrite 規則寫在 server 或 vhost 層，正規化程序會「帶前綴與不帶前綴都試一次」，又是一種分岔。

→ [Ch 13 DocumentRoot Confusion 與 local gadgets](./13-documentroot-confusion.md)
