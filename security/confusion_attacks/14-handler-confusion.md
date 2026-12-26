# Ch 14 — Handler Confusion：r->handler vs r->content_type

> **目標**：理解 httpd 一個從 1996 年留到今天的 fallback——`r->handler` 為空時改用 `r->content_type` 當處理器名稱——如何讓「決定由誰處理」和「回應的 MIME 型別」兩件事共用同一個欄位而互相污染，以及怎麼偵測與修補。

> **本章定位**：導讀 + 偵測/修補。完整技術細節見 [DEVCORE 原始研究](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)。相關 CVE 於 httpd 2.4.60 修補。

## 為什麼需要這個？

處理一個請求的最後一步是決定「誰來產生回應」——mod_php？mod_cgi？mod_proxy？這由 `r->handler` 決定。另有一個欄位 `r->content_type` 決定回應的 `Content-Type` 標頭。照直覺這是兩件無關的事。但 httpd 的 `ap_invoke_handler()`（`server/config.c`）裡有一行 1996 年留下的 fallback：**`r->handler` 為空時，就拿 `r->content_type` 的值當處理器名稱**。於是這兩個本該無關的欄位，共用了同一條決策路徑。

## 先建立直覺

```text
   正常：  r->handler = "php-script"      → 交給 PHP
           r->content_type = "text/html" → 回應標頭

   fallback（r->handler 空）：
           用 r->content_type 的字串當「要找的處理器名」
           → 「回應型別」這個欄位，意外決定了「由誰執行」
```

一個設計來描述「輸出長怎樣」的欄位（MIME type），在某條路徑上變成了「決定誰來執行」的控制欄位。只要攻擊者能影響 `content_type`，就可能間接選擇處理器。

## 核心機制與兩種影響形狀

- **覆寫 handler 致原始碼洩漏**：在特定模組互動下（原始研究示範了配合某版 ModSecurity 對錯誤回傳值處理不當的情形），錯誤處理路徑會把 `content_type` 設成 `text/html`，導致本該被 PHP 執行的檔案，以純文字（原始碼）形式回傳。影響等級：**原始碼/機密洩漏**。此路徑在 httpd 2.4.44 的請求解析變更後被部分遮蔽，但觸發它的根因（模組對回傳值處理不一致）仍可能存在於某些模組組合。
- **CGI local redirect 選任意 handler**：RFC 3875 §6.2.2 允許 CGI 回應一個「本機重導」（`Location:` 指向本機路徑），httpd 的 `ap_internal_redirect_handler()` 會把 `content_type` 複製到新的內部請求。於是一個能控制 CGI 回應標頭的情境（例如回應標頭注入），能透過 `content_type` 間接指定由哪個模組 handler 接手。影響等級：依被選到的 handler 而定，最高可達 **SSRF／任意模組處理**。這是 [Ch 15](./15-cgi-local-redirect-ssrf.md) 的主題。

> 這兩者的共同根：**一個欄位身兼「資料」（MIME 型別）與「控制」（處理器選擇）兩種角色**。這正是 [Ch 1](./01-confusion-overview.md) 說的「資料與控制混用」在伺服器內部的版本。

## 怎麼偵測

1. **回應型別異常監控**：對「應該被執行的動態檔」（`.php` 等）監看其回應的 `Content-Type`。出現 `text/html` 或 `text/plain` 且內容像原始碼，是強訊號。
2. **原始碼外洩特徵**：在出站回應（或 WAF）上比對 `<?php`、`#!/usr/bin`、常見設定鍵名等原始碼特徵。
3. **設定與版本稽核**：盤點是否用 `AddType`／`AddHandler` 綁定動態內容、ModSecurity 版本、httpd 是否 < 2.4.60。
4. **CGI 回應標頭稽核**（接 Ch 15）：盤點哪些 CGI/應用會把使用者輸入反射進回應標頭。

### 實際偵測：靜態稽核規則（CA-05）

[Ch 16](./16-case-apache-chain.md) 的 `httpd_confusion_audit.py` 用 **CA-05** 抓這章的體質：設定裡有 `AddType application/x-httpd-php`（隱性綁定、會走 `content_type` fallback 那條路）、卻**全檔找不到** `SetHandler`（明確綁定）。比對邏輯是「有 AddType-PHP 且 `not re.search(r'^\s*SetHandler', text, re.M)`」。在 Ch 16 的 `sample-vuln.conf` 上命中第 21 行。修法正是把隱性的 `AddType` 綁定換成明確的 `SetHandler`——換掉之後 CA-05 就不再觸發，這也是 `good.conf` 不中這條的原因。

## 怎麼修

- **升級 httpd 2.4.60+**，並更新 ModSecurity 到修正回傳值處理的版本。
- **用 `SetHandler` 明確綁定處理器**，而不是依賴 `AddType`／MIME 的隱性路徑；明確的 `SetHandler` 不吃 `content_type` fallback。
- **關閉用不到的 handler／模組**，縮小「能被選到」的集合。
- **防回應標頭注入**（接 Ch 15）：嚴格驗證 CGI/應用能寫進回應標頭的內容，尤其 `Location:` 與 `Content-Type:`。
- **縱深**：出站過濾原始碼特徵，作為洩漏發生時的最後一道。

## 對比與取捨

| 做法 | 效果 | 代價 |
|---|---|---|
| 升級 + 更新 ModSecurity | 修已知觸發路徑 | 不改設定仍可能有其他模組組合 |
| `SetHandler` 取代 `AddType` 綁定 | 斷開 handler/content_type fallback | 要重寫既有設定 |
| 出站原始碼特徵過濾 | 洩漏時的縱深 | 可能誤判、需調規則 |

## 踩雷集錦

1. **以為 handler 和 content_type 無關**：它們在 `r->handler` 為空時共用決策路徑，這是整章的根。
2. **依賴 `AddType` 綁定動態內容**：隱性綁定正好是吃 fallback 的那條路；`SetHandler` 才明確。
3. **只升級 httpd、忘了 ModSecurity**：原始研究的觸發點之一在 ModSecurity 對回傳值的處理，兩邊都要更新。
4. **忽略 CGI 回應標頭這個入口**：Ch 15 會看到它如何把 Handler Confusion 放大。

## 本章重點整理

- 1996 年的 fallback 讓 `r->content_type`（MIME 型別）在 `r->handler` 為空時變成處理器選擇依據。
- 影響：原始碼洩漏、經 CGI local redirect 選任意 handler（→ Ch 15 的 SSRF）。
- 修補核心：升級 httpd + ModSecurity、用 `SetHandler` 明確綁定、關閉無用模組、防回應標頭注入。

## 自我檢核

- [ ] 能解釋為什麼一個「MIME 型別」欄位會決定「由誰執行」
- [ ] 說得出 `SetHandler` 與 `AddType` 在這個 fallback 下的差別
- [ ] 能列出偵測原始碼洩漏的兩個訊號
- [ ] 知道為什麼升級 httpd 之外還要顧 ModSecurity 版本

## 延伸閱讀

- **[Confusion Attacks（DEVCORE）](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai
  - **讀哪裡**：「Handler Confusion」整節（含 ModSecurity 觸發路徑與 `ap_invoke_handler` 的 fallback 細節）
  - **和本章的關聯**：本章是其防禦面整理
- **[RFC 3875 — The CGI Specification §6.2.2 Local Redirect Response](https://www.rfc-editor.org/rfc/rfc3875)**
  - **讀哪裡**：§6.2 的回應型別，特別是本機重導
  - **和本章的關聯**：解釋 Ch 15 為何 CGI 能觸發內部重導而複製 content_type
- **[Apache mod_mime / core — SetHandler / AddType / AddHandler](https://httpd.apache.org/docs/2.4/mod/mod_mime.html)**
  - **讀哪裡**：三者語意差異
  - **前提**：本章修補建議直接對應這些指令

下一章把 Handler Confusion 的第二種影響——CGI local redirect 選任意 handler——單獨拆開看，它是 SSRF 的來源。

→ [Ch 15 CGI local redirect：任意 handler 與 SSRF](./15-cgi-local-redirect-ssrf.md)
