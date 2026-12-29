# Ch 11 — httpd 的 request_rec 與模組管線

> **目標**：看懂 Apache httpd 把一個請求交給一連串模組處理、而這些模組共用同一個可變狀態（`request_rec`）的架構——這是 Part 2 所有「欄位混淆」的結構性根源。本章是理解層，後面幾章在這個模型上談偵測與修補。

> **本章定位**：Part 2（Ch 12–16）討論的 Apache Confusion Attacks 是一組已公開、已在 httpd 2.4.60 修補的漏洞。基於本課的[邊界原則](./README.md#這門課的邊界請先讀)，這幾章採**導讀 + 偵測/修補**取向：把成因原理講清楚、教你怎麼稽核與修，再指向 Orange Tsai 的原始研究看完整技術細節，而**不**在 lab 裡重現可運作的攻擊鏈。本章（架構）則照一般深度寫。

## 為什麼需要這個？

你可能看過這種 Apache 設定，覺得理所當然：

```apache
RewriteRule "^/user/(.+)$"  "/var/www/users/$1/profile"
<Files "admin.php">
    Require valid-user
</Files>
```

兩條規則各自看都沒問題。但 Part 2 要講的一整類漏洞，問題不在任何一條規則本身，而在於：**處理這個請求的十幾個模組，對「現在這個請求指的是哪個檔案、該走哪個處理器」並沒有共識**。一條規則改了某個欄位，另一個模組用它時卻以為那是別的意思。

要理解這種「各說各話」怎麼發生，得先看 httpd 的處理架構：請求不是被單一函式處理，而是流過一條由模組組成的管線，而管線上所有人共用同一塊便條紙。

## 先建立直覺

把一個 HTTP 請求的處理想成一張工單，在工廠的流水線上被一站一站加工：

```text
         一個 HTTP 請求
              │
              ▼
   ┌────────────────────────────────────────┐
   │        request_rec（共用工單）          │
   │  uri / filename / handler / content_type│
   │  / path_info / args ...                 │
   └────────────────────────────────────────┘
        ▲        ▲         ▲          ▲
        │        │         │          │   每一站都能「讀」也能「改」這張工單
   ┌────┴──┐ ┌───┴───┐ ┌───┴────┐ ┌───┴────┐
   │mod_   │ │mod_   │ │mod_    │ │mod_    │
   │rewrite│ │alias  │ │proxy   │ │php/cgi │
   └───────┘ └───────┘ └────────┘ └────────┘
   translate  map_to    fixups     handler
     _name    storage    階段       階段
```

關鍵就是中間那張共用工單 `request_rec`。它是一個大結構，整條管線的模組都拿到同一個指標，誰都能改。流水線的好處是模組化、可插拔；它的代價是——**沒有人保證「我寫進 `filename` 的意思」和「下一站讀 `filename` 時以為的意思」一致**。

> 如果你對「兩個元件對同一份資料認知不一致 = 漏洞」這個模型還不熟，先回看 [Ch 1 — 總覽](./01-confusion-overview.md) 的分類法。Part 2 整個就是其中「(b) 欄位語意歧義」的教科書案例。

## 核心概念：request_rec 與處理階段

httpd 處理一個請求時，會依序跑過一串「hook」（掛鉤點），每個階段讓有註冊的模組出手。和 Part 2 最相關的幾個階段：

| 階段（hook） | 做什麼 | 典型模組 | 會動 request_rec 的哪個欄位 |
|---|---|---|---|
| `post_read_request` | 請求剛讀進來 | mod_setenvif | headers、subprocess_env |
| `translate_name` | 把 URL 映射到檔案系統路徑 | mod_rewrite、mod_alias | `r->filename`、`r->uri` |
| `map_to_storage` | 決定實體儲存與套用哪些 `<Directory>` | core | per-dir config |
| `fixups` | 處理前最後調整 | 很多 | 各種 |
| `handler` | 真正產生回應 | mod_php、mod_cgi、mod_proxy | 用 `r->handler` / `r->content_type` 決定誰接手 |

`request_rec`（定義在 `include/httpd.h`）裡和 Part 2 直接相關的欄位：

```c
struct request_rec {
    char *uri;              // 請求的 URL path
    char *filename;         // 「應該」是對應的檔案系統路徑
    char *path_info;        // PATH_INFO
    char *args;             // query string（? 後面）
    const char *handler;    // 要用哪個處理器（模組名）
    char *content_type;     // 回應的 Content-Type
    // ... 還有數十個欄位
};
```

本章不要求你背這些。要記住的是一件事：**`filename`、`handler`、`content_type` 這些欄位，在管線不同階段被不同模組寫入與讀取，而各模組對它們的「型別」理解並不統一**——有的把 `filename` 當檔案系統路徑，有的把它當還帶著 URL 語法（可以有 `?`、需要再解碼）的字串。Ch 12–14 就是這三個欄位各自的故事。

## 底層機制：共用可變狀態為什麼生歧義

問題的形狀可以抽象成三個條件同時成立：

```text
1. 一塊可變狀態（request_rec 的某欄位）被多個模組共用
2. 這些模組對該欄位的「意義／格式」假設不同
   （路徑 vs URL、處理器名 vs MIME type …）
3. 攻擊者能影響該欄位的內容（透過 URL、標頭、上傳檔名…）

→ 於是：模組 A 依它的假設寫入／驗證，模組 B 依它的假設使用，
  兩者對同一份 bytes 得出不同結論 = confusion
```

這不是 Apache 寫得特別爛。任何「用一個共用結構傳遞請求狀態、再交給一串可插拔模組」的設計，都內建這個風險。Apache 的特別之處只是：它歷史夠久（有些 fallback 從 1996 年留到現在）、模組夠多、設定夠靈活，於是歧義的組合特別豐富。

> **版本釘定**：Part 2 討論的問題在 **httpd 2.4.60（2024-07-01）** 一次修了一批（CVE-2024-38472…39573 等）。本課用到的靶若是 2.4.60 以後，多數分歧已被修掉；要觀察「修補前的行為」需用更舊版本，且**僅在你自己的隔離環境**。

## 動手觀察：看一個請求流過哪些模組

你可以在自己的容器裡把處理流程「點亮」，這是純觀察、不涉及攻擊：

```apache
# httpd.conf 片段（示意，取自官方 mod_rewrite 文件的 log 設定結構）
LogLevel alert rewrite:trace3
```

開到 `trace3` 後，error log 會逐步印出 mod_rewrite 每一步把 `uri`／`filename` 改成什麼。親眼看它「改寫→再改寫」的過程，你就能理解為什麼某個模組最後拿到的 `filename` 會和你以為的不同。這也正是 Ch 16 要教的**偵測手法**的基礎：用 rewrite trace 與 access log 比對「請求想要的」與「實際命中的」。

## 對比與取捨

| 設計 | 好處 | 代價 |
|---|---|---|
| 共用 `request_rec` + 模組管線 | 極度可擴充、模組可插拔、效能好（不複製狀態） | 欄位語意沒有型別保證，跨模組歧義 |
| 每階段傳不可變、型別明確的物件 | 難以產生欄位混淆 | 效能與彈性下降，改造成本高 |
| 單體式請求處理（無管線） | 行為可預測 | 失去模組生態 |

httpd 選了第一種，這是它生態繁榮的原因，也是 Part 2 存在的原因。理解這個取捨，你在設計自己的中介軟體管線時就知道：**共用可變的請求狀態，要嘛給欄位嚴格型別、要嘛在每個信任決策點重新正規化**。

## 踩雷集錦

1. **以為「設定正確每條規則」就安全**：Part 2 的洞多半出在「兩條各自正確的規則交互作用」，不是單條寫錯。稽核時要看模組之間的互動，不只看單行。
2. **把 `r->filename` 當成一定是乾淨的檔案系統路徑**：在某些模組手上它還帶著 URL 語法（未解碼、可含 `?`）。這是 Ch 12 的核心。
3. **以為 `<Files>` 和 `<Location>` 可以互換**：前者比對 `r->filename`（檔案系統視角），後者比對 `r->uri`（URL 視角）。兩者在被混淆的輸入下會給出不同判定——Ch 12 的存取控制繞過就源於此。
4. **假設 `r->handler` 一定有值**：空的時候 httpd 有個 1996 年留下的 fallback 會改用 `content_type`，這是 Ch 14 的根源。

## 進階：再往深一層

想把這個架構讀到原始碼層級，`server/request.c` 的 `ap_process_request_internal()` 是主幹，它依序呼叫各階段的 hook；`server/config.c` 的 `ap_invoke_handler()` 是 Ch 14 那個 `handler`／`content_type` fallback 的所在。`modules/mappers/mod_rewrite.c` 裡的 `splitout_queryargs()` 是 Ch 12 「在 `?` 處截斷」的來源。你不需要現在讀，但知道它們在哪，Ch 12–14 讀起來會從「據說」變成「我查過」。

## 本章重點整理

- httpd 把請求交給一條模組管線，管線共用一個可變的大結構 `request_rec`。
- `filename`、`handler`、`content_type` 等欄位被不同模組以不同假設讀寫，這是 Part 2 所有混淆的結構根源。
- 共用可變請求狀態是彈性與效能的取捨代價；防禦的通則是「給欄位嚴格型別」或「在每個信任決策點重新正規化」。

## 自我檢核

- [ ] 能用自己的話說明「為什麼共用 `request_rec` 會導致跨模組歧義」
- [ ] 說得出 `<Files>` 與 `<Location>` 比對的欄位不同，以及為何這會造成判定差異
- [ ] 知道 `r->handler` 為空時 httpd 會拿什麼頂替
- [ ] 能指出在你自己設計的請求處理管線裡，哪裡有同樣的「共用可變狀態」風險

## 延伸閱讀

- **[Confusion Attacks: Exploiting Hidden Semantic Ambiguity in Apache HTTP Server](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai（DEVCORE / Black Hat USA 2024）
  - **這篇說什麼**：Part 2 的原始研究，把三類 confusion（Filename／DocumentRoot／Handler）與對應 CVE 講得最完整
  - **讀哪裡**：先讀開頭對 `request_rec` 與模組互動的說明，對應本章；各分類細節留到 Ch 12–14 對照
  - **為什麼值得讀**：這是題目的出處，後面每章都會回來引用
- **[Apache HTTP Server — Request Processing（官方開發者文件）](https://httpd.apache.org/docs/2.4/developer/request.html)**
  - **讀哪裡**：各 hook 階段（`translate_name`、`map_to_storage`、`fixups`、`handler`）的順序與職責
  - **和本章的關聯**：本章的階段表就是依這份文件；它是「誰在什麼階段動哪個欄位」的權威來源
- **[mod_rewrite 官方文件 — RewriteLog / LogLevel](https://httpd.apache.org/docs/2.4/mod/mod_rewrite.html)**
  - **讀哪裡**：trace 等級設定那段；本章「動手觀察」用的就是它
  - **前提**：有一個自架的 httpd 容器可以改 `LogLevel`

理解了管線與共用狀態，我們進到第一個具體欄位：`r->filename`——它到底是檔案系統路徑，還是一段還沒解析完的 URL？

→ [Ch 12 Filename Confusion：r->filename 當 URL 還是路徑](./12-filename-confusion.md)
