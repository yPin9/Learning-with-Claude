# Ch 15 — CGI local redirect：任意 handler 與 SSRF

> **目標**：理解 CGI 的「本機重導」回應如何讓攻擊者間接選擇由哪個 httpd 模組 handler 接手、進而觸發 SSRF 等影響，以及怎麼在 CGI 回應標頭與出站連線兩端偵測與阻擋。

> **本章定位**：導讀 + 偵測/修補。完整技術細節見 [DEVCORE 原始研究](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)。相關 CVE 於 httpd 2.4.60 修補。

## 為什麼需要這個？

[Ch 14](./14-handler-confusion.md) 說 `r->content_type` 會在 fallback 下決定處理器。這一章看它最有影響力的觸發方式：**CGI 程式自己回應的標頭**。依 RFC 3875，CGI 可以回一個「本機重導」（`Location:` 指向本機資源），httpd 會發起一個內部請求（`ap_internal_redirect_handler()`），並把原請求的 `content_type` 複製過去。如果攻擊者能影響 CGI 的回應標頭，就能透過這條路間接指定「由哪個模組 handler 處理這個內部請求」。

## 先建立直覺

```text
   使用者輸入 ──► CGI 程式 ──► 回應標頭（含 Location: 與 content_type）
                                          │
             httpd 看到本機 Location → 發內部請求，帶著被複製的 content_type
                                          │
             content_type 在 fallback 下 → 選定某個模組 handler（可能是 proxy）
                                          │
                              → 出站連線 / 存取受限資源（SSRF 等）
```

本該只是「告訴瀏覽器換頁」的 `Location:`，變成了「在伺服器內部重新路由並選擇執行模組」的控制訊號。

## 核心機制與影響等級

要同時成立的條件：

1. 有啟用的 CGI（mod_cgi/mod_cgid 等）；
2. CGI 會把**使用者可控內容反射進回應標頭**（典型是回應標頭注入／CRLF）；
3. httpd 版本與設定讓 `content_type` fallback 與內部重導生效。

影響等級（**分類，不是操作步驟**）：

- 透過被選到的 handler 存取本該受限的資源（例如繞過「僅限本機」的狀態頁）。
- 經由 proxy 類 handler 發起**伺服器端請求（SSRF）**，進而可能觸及內網或雲端 metadata 端點。研究指出，httpd 的 proxy 會加上 `X-Forwarded-For`，這點讓部分雲端 metadata 的保護會擋下——這既是攻擊的限制，也是你防守的提示。

> 本章不提供可運作的 SSRF 序列或把它導向取得憑證的步驟。我們要的是：知道條件長怎樣 → 偵測它 → 斷掉它。

## 怎麼偵測

1. **CGI 回應標頭稽核**：盤點所有 CGI／應用程式，找出會把請求參數反射進回應標頭的點，特別是 `Location:`、`Content-Type:`。這些是回應標頭注入的候選。
2. **回應標頭注入測試**：對這些點做 CRLF／控制字元注入的輸入驗證測試（防禦性測試，驗證是否被正確拒絕）。
3. **出站連線監控**：Web 伺服器帳號理論上很少主動對內網或 `169.254.169.254` 之類位址發連線——把這類出站當告警訊號。
4. **內部重導可見性**：開啟足夠的 log，觀察是否有請求在內部被重導到非預期的 handler。

### 實際偵測：回應標頭值驗證器

本章的觸發前提是「使用者可控內容反射進回應標頭」（典型是 CRLF 注入），這屬應用層、靜態設定稽核看不到。防守方該在「任何把值寫進回應標頭之前」擋下 CR/LF 與控制字元。一支可跑的驗證器：

```python
import re
CTRL = re.compile(r'[\x00-\x1f\x7f]')       # CR/LF 都在這個範圍內
def header_value_safe(v: str):
    bad = [(i, f"U+{ord(c):04X}") for i, c in enumerate(v) if CTRL.search(c)]
    return (len(bad) == 0, bad)              # (是否安全, 命中位置與碼位)
```

對四種輸入的**實際輸出**：

```text
正常       safe=True  hits=[]
換行注入     safe=False hits=[(3, 'U+000D'), (4, 'U+000A')]
裸 LF     safe=False hits=[(3, 'U+000A')]
內嵌 NUL   safe=False hits=[(3, 'U+0000')]
```

重點：注意「裸 LF」也要擋——有些防護只擋完整的 `\r\n`，但單一 `\n` 在不少 HTTP 處理器眼中就足以換行、插入新標頭。白名單（只允許該標頭合法的字元集，例如 `Location` 只允許 URL 安全字元）比黑名單更穩，道理同 [Ch 8](./08-filename-smuggling.md) 的檔名白名單。把這道放進所有「反射使用者輸入到回應標頭」的程式碼路徑，就斷掉了本章整條路的前提。

## 怎麼修

- **升級 httpd 2.4.60+**。
- **消除回應標頭注入**：CGI／應用對寫進回應標頭的值做嚴格驗證與編碼，禁 CR/LF 與控制字元；這是斷掉本章整條路的根本。
- **關閉用不到的模組**（尤其各種 proxy handler 若非必要）：縮小能被 `content_type` 選到的 handler 集合。
- **出站最小權限**：限制 Web 伺服器能主動連線的目的地（egress filtering）；對雲端 metadata 採用 IMDSv2／要求標頭等保護。
- **縱深**：對 CGI 可設的標頭集合做白名單，不信任 CGI 回傳的任意標頭。

## 對比與取捨

| 做法 | 效果 | 代價 |
|---|---|---|
| 升級 2.4.60 | 修已知內部重導/handler 選擇問題 | 不改應用仍有標頭注入面 |
| 消除回應標頭注入 | 斷掉觸發前提 | 需逐一審 CGI/應用 |
| egress filtering + IMDSv2 | 把 SSRF 影響壓到最小 | 需網路與雲端設定 |

最有效的是第二項：沒有回應標頭注入，這條路就起不來。升級與 egress 是縱深。

## 踩雷集錦

1. **以為 `Location:` 只是前端換頁**：在 CGI 回應裡，它能觸發伺服器內部重導與 handler 重選。
2. **只防「輸出到 body 的 XSS」、忘了標頭**：回應**標頭**注入是本章前提，和 body XSS 是不同的輸出位置。
3. **留著不必要的 proxy handler**：它們是 SSRF 能被選到的目標，非必要就關。
4. **沒做 egress filtering**：SSRF 的殺傷力多半來自能連到內網/metadata；限制出站是性價比最高的縱深。

## 本章重點整理

- CGI 的本機 `Location:` 重導會讓 httpd 複製 `content_type` 到內部請求，間接選擇 handler。
- 前提是「CGI 回應標頭可被使用者影響」；影響可達 SSRF。
- 修補核心：消除回應標頭注入（根本）＋ 升級 ＋ 關無用 proxy handler ＋ egress filtering/IMDSv2。

## 自我檢核

- [ ] 能說出觸發這條路需要同時成立的三個條件
- [ ] 解釋為什麼「回應標頭注入」是比「body XSS」更關鍵的前提
- [ ] 列出把 SSRF 影響最小化的兩個網路/雲端措施
- [ ] 知道為何「消除標頭注入」比「升級」更根本

## 延伸閱讀

- **[Confusion Attacks（DEVCORE）](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai
  - **讀哪裡**：Handler Confusion 中 CGI local redirect 與 SSRF 的段落（含可選到的模組清單與 `X-Forwarded-For` 限制）
  - **和本章的關聯**：本章是其防禦面
- **[RFC 3875 §6.2.2 — Local Redirect Response](https://www.rfc-editor.org/rfc/rfc3875)**
  - **讀哪裡**：本機重導的定義與伺服器該有的行為
  - **為什麼值得讀**：說明這個「合法功能」如何被用成內部重導入口
- **[OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)**
  - **讀哪裡**：egress filtering 與 metadata 保護段落
  - **和本章的關聯**：本章 SSRF 影響最小化的具體做法來源

下一章把 Part 2 收束：在一個自架的舊版靶上，示範如何用偵測手法「看見」一處分歧，並給出完整的升級與設定強化方案。

→ [Ch 16 案例重現：在 2.4.59 靶上串一條鏈](./16-case-apache-chain.md)
