# Ch 13 — DocumentRoot Confusion 與 local gadgets

> **目標**：理解 httpd 在 server／vhost 層做路徑正規化時「帶 DocumentRoot 前綴與不帶都試一次」的行為如何讓可控前綴直達檔案系統，以及為什麼 Debian／Ubuntu 的預設套件會把這件事放大成實際風險——重點在偵測與修補。

> **本章定位**：導讀 + 偵測/修補。完整技術細節見 [DEVCORE 原始研究](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)。相關修補於 httpd 2.4.60。

## 為什麼需要這個？

[Ch 12](./12-filename-confusion.md) 是「`r->filename` 被截斷」。這一章是另一種：**當 `RewriteRule` 寫在 server config 或 `<VirtualHost>`（而非 `.htaccess`）裡**，httpd 的 `prefix_stat` 會嘗試把 rewrite 結果「加上 DocumentRoot 前綴」和「不加」兩種都 stat 一次，看哪個存在。這代表一個攻擊者可控的目標前綴，有機會被當成**絕對路徑**直接命中檔案系統，跳出 DocumentRoot。

## 先建立直覺

```text
   RewriteRule 產生的目標：  html/<使用者可控>
                                   │
            prefix_stat 試兩次：
              (1) <DocumentRoot>/html/<可控>   ← 預期
              (2) /html/<可控>                 ← 竟然也試！可控前綴 → 絕對路徑
```

本該被關在 DocumentRoot 這個「院子」裡的開檔，因為第 (2) 次嘗試，可能跑到院子外面去。配合 [Ch 12](./12-filename-confusion.md) 的截斷（把固定後綴如 `.html` 剪掉），可控的範圍更大。

## 核心機制與三種影響形狀

以下是**影響分類與偵測要辨認的樣態**，不是攻擊步驟：

- **原始碼洩漏（source disclosure）**：某些映射（如 `ScriptAlias` 對絕對路徑不生效）會讓本該被執行的 CGI／PHP 檔，改以原始碼形式被讀出。影響等級：**機密外洩**（含寫在原始碼裡的金鑰、DB 密碼）。
- **Local gadgets**：預設 `<Directory />` 是 `Require all denied`，但 **Debian／Ubuntu 的套件**常對 `/usr/share` 開 `Require all granted`。於是系統上「剛好裝了的套件」裡的檔案變成可達的「零件」——研究點名過 websocketd 的 env dump、舊版 PHPUnit（CVE-2017-9841）、預設密碼的 phpLiteAdmin 等。影響等級視 gadget 而定，最高到 **RCE**。
- **符號連結越獄**：Debian／Ubuntu 預設 `<Directory />` 帶 `Options FollowSymLinks`，而套件在 `/usr/share` 下放了不少指向 `/etc`、`/var` 的 symlink（cacti、solr、mediawiki、simplesamlphp…）。順著 symlink，DocumentRoot 外的設定檔（含秘密）變得可達。研究展示過一條雙跳 symlink 讀到某 Rails 應用 secret、進而偽造 cookie 的鏈——**本課只講到「為何可達」與怎麼擋，不重現該鏈**。

## 怎麼偵測

1. **設定稽核腳本**：抓出(a) server/vhost 層把使用者輸入放進 `RewriteRule` 替換式前綴的規則；(b) 任何對 `/usr/share` 或系統目錄開 `Require all granted` 的區塊；(c) 根 `<Directory />` 是否仍帶 `FollowSymLinks`。
2. **盤點暴露的套件檔**：列出 DocumentRoot 與被授權目錄下，哪些是「剛好裝了的套件」帶進來的 `.php`/設定檔/symlink——這些就是潛在 gadget。
3. **symlink 掃描**：對可達目錄遞迴找 symlink，標出指向 DocumentRoot 外（尤其 `/etc`、`/var`）的連結。

### 實際偵測：靜態稽核規則（CA-02 / CA-03）

[Ch 16](./16-case-apache-chain.md) 的 `httpd_confusion_audit.py` 把這章的兩個要害編成設定稽核規則：

- **CA-02**：追蹤 `<Directory 路徑>`…`</Directory>` 區塊，若路徑落在系統目錄（`/usr/share`、`/usr/lib`、`/opt`、`/var/lib`…）且區塊內有 `Require all granted`，就標 HIGH——這正是 local gadgets 的暴露面。
- **CA-03**：只在根 `<Directory "/">` 區塊內，抓 `Options … FollowSymLinks`（且非 `SymLinksIfOwnerMatch`）——symlink 越獄的前提。

在 Ch 16 的 `sample-vuln.conf` 上，CA-03 命中第 5 行（根目錄的 `FollowSymLinks`）、CA-02 命中第 11 行（`<Directory "/usr/share">` 的 `Require all granted`）。這兩條是「設定一掃就該跳出來」的高價值偵測——symlink 掃描（上面第 3 點）則補上「套件實際放了哪些危險連結」這個設定看不到的執行期事實。

## 怎麼修

- **升級 httpd 2.4.60+**。
- **根目錄收緊**：`<Directory />` 設 `Require all denied` 且**移除 `FollowSymLinks`**（改用 `SymLinksIfOwnerMatch` 或完全關閉），只對真正需要的目錄逐一開放。
- **不要對 `/usr/share` 這類系統目錄開 `Require all granted`**；Web 內容應放在專屬 DocumentRoot，不與系統套件目錄重疊。
- **秘密不要放在 Web 可達路徑或原始碼裡**；用環境變數／外部 secret store，這樣就算發生原始碼洩漏也不致命（縱深）。
- **移除用不到的套件**：少一個裝在 `/usr/share` 的 web 套件，就少一個 gadget。

## 對比與取捨

| 做法 | 效果 | 代價 |
|---|---|---|
| 升級 2.4.60 | 修已知 prefix 處理問題 | 不改設定仍有暴露面 |
| 關 FollowSymLinks + 根目錄預設拒絕 | 直接斷掉 symlink 越獄與多數 gadget 可達性 | 要逐目錄重新開放，初期較煩 |
| 秘密移出原始碼/Web 路徑 | 讓原始碼洩漏不致命 | 需改部署流程 |

## 踩雷集錦

1. **以為 gadget 要「我自己裝的漏洞程式」才有**：不是，是**作業系統套件**順手放進 `/usr/share` 的檔案。你沒注意到它們存在，正是風險。
2. **留著預設的 `FollowSymLinks`**：Debian/Ubuntu 預設開，很多人沒動過。這是 symlink 越獄的前提。
3. **把 config/secret 放進 Web 目錄或寫死在 `.php`**：一旦發生原始碼洩漏就直接交出金鑰；秘密外置是關鍵縱深。

## 本章重點整理

- `prefix_stat` 帶／不帶 DocumentRoot 前綴都試，使可控前綴可能變絕對路徑、跳出 DocumentRoot。
- 三種影響：原始碼洩漏、local gadgets（來自 OS 套件）、symlink 越獄。
- 修補核心：升級 + 根目錄預設拒絕且關 FollowSymLinks + 秘密外置 + 移除無用套件。

## 自我檢核

- [ ] 能解釋 `prefix_stat` 的「兩次嘗試」為何讓開檔跳出 DocumentRoot
- [ ] 說得出為什麼 Debian/Ubuntu 的預設讓這件事更危險
- [ ] 能寫出稽核腳本的三個檢查點（rewrite 前綴、Require all granted、FollowSymLinks）
- [ ] 知道「秘密外置」為什麼是對原始碼洩漏的有效縱深

## 延伸閱讀

- **[Confusion Attacks（DEVCORE）](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai
  - **讀哪裡**：「DocumentRoot Confusion」整節（含 local gadgets 清單與 symlink 鏈的完整細節）
  - **和本章的關聯**：本章是其防禦面；gadget 與鏈的技術細節讀原文
- **[Apache core 文件 — Options / Require](https://httpd.apache.org/docs/2.4/mod/core.html#options)**
  - **讀哪裡**：`FollowSymLinks`、`SymLinksIfOwnerMatch`、`Require` 的語意
  - **和本章的關聯**：本章修補建議直接對應這些指令
- **[Apache 2.4 security advisories](https://httpd.apache.org/security/vulnerabilities_24.html)**
  - **讀哪裡**：2.4.60 批次中與 rewrite 前綴相關的條目
  - **前提**：用來確認你的版本是否受影響

下一章進到第三個欄位：`r->handler` 與 `r->content_type` 之間一個從 1996 年留到今天的 fallback。

→ [Ch 14 Handler Confusion：r->handler vs r->content_type](./14-handler-confusion.md)
