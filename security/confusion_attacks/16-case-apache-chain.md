# Ch 16 — 案例：在舊版靶上偵測並修補一處分歧

> **目標**：把 Ch 12–15 的偵測與修補手法收束成一套可操作流程——在你自己隔離的舊版 httpd 靶上「看見」一處欄位分歧（純觀察），辨認它屬於哪一類 confusion，然後產出完整的升級與設定強化方案。

> **本章定位**：導讀 + 偵測/修補演練。本章示範的是**偵測與加固流程**，不是可運作的攻擊鏈；用到的日誌片段標為示意者即為示意。完整攻擊技術請見 [DEVCORE 原始研究](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)。所有操作僅在你自有、隔離、無對外服務的環境。

## 為什麼需要這個？

前四章把三類 confusion 拆開講。真實的稽核不會告訴你「這裡是 Handler Confusion」——你看到的是一堆設定和日誌，要自己判斷「這個請求的授權視角和執行視角有沒有分岔」。這一章把偵測變成一條可重複的流程。

## 先建立直覺：防守方的工作迴圈

```text
   1. 隔離重建   →  2. 點亮可見性  →  3. 找分歧      →  4. 歸類
   （舊版靶，      （rewrite trace、   （差分：授權      （Filename?
     離線）          詳細 log）          視角 vs 執行      DocumentRoot?
                                        視角是否一致）      Handler?）
                                                              │
   6. 驗證修補  ←  5. 修補         ←─────────────────────────┘
   （分歧消失）     （升級 + 設定強化）
```

重點在第 3 步：**我們不是在「打穿」靶，而是在「量測兩個視角是否一致」**。分歧存在本身就是結論，不需要把它推到 RCE。

## Step 1：隔離重建一個舊版靶

為了觀察「修補前」的行為，需要一個舊於 2.4.60 的 httpd。**只在離線、隔離的 Docker 網路裡**，不要對外開埠：

```bash
# 示意：建立隔離網路，容器不發佈對外埠（只在 lab 內互通）
docker network create --internal cc-lab-net
# 用一個舊版 tag（僅供自有環境觀察；請勿用於任何線上服務）
```

> **認識論誠實**：本課主機預設拉到的 `httpd:2.4` 是已修補的新版（2.4.60+），在它上面**觀察不到**這些分歧——這本身就是「升級有效」的證據。要看修補前行為，得指定舊 tag，且僅限隔離環境。本章後面的「修補前」日誌片段以 `（示意）` 標註，因為在已修補主機上不會真的跑出來。

## Step 2：點亮可見性

```apache
# httpd.conf 片段
LogLevel rewrite:trace3 core:info
```

`rewrite:trace3` 會逐步輸出 mod_rewrite 對 `uri`／`filename` 的每次改寫（見 [Ch 11](./11-httpd-request-rec-pipeline.md)）。這是你「看見」欄位怎麼被改的窗口。

## Step 3：量測兩個視角是否一致（偵測核心）

對同一條路由，我們比對兩個問題的答案：

- **授權視角**：存取控制模組（`<Files>`／`<Location>`／`Require`）認為這個請求指向哪個資源？
- **執行視角**：最後實際開檔／交給哪個 handler 的是哪個資源？

用本課的 differ.py 思路把它自動化（純觀察，不送攻擊 payload，只送「帶有歧義字元的合法請求」並看兩視角是否分岔）：

```python
# detect_divergence.py（骨架）— 對一組「歧義探針」比對授權視角與執行視角
# 探針：路徑中帶 %3F / %2F 等編碼字元的合法請求
# 授權視角：解析出存取控制會比對的資源名
# 執行視角：解析出最終 filename / handler
# 兩者不一致 → 標記此路由為「confusion 風險」
```

示意輸出（在舊版靶上觀察到分歧時的形狀）：

```text
route=/user/<probe>   authz_sees="profile"   exec_opens="<probe>"   => DIVERGENCE (Filename)   （示意）
route=/admin.php<probe> authz="checked"       exec_handler=php-fpm   => DIVERGENCE (Filename)   （示意）
```

看到 `DIVERGENCE`，你就有了一個具體、可報告的發現，且已經歸好類——不需要也不應該把它推進成攻擊。

## Step 4：歸類（對照 Ch 12–15）

| 你觀察到的分歧 | 類別 | 回看章節 |
|---|---|---|
| 授權比對的檔名 ≠ 實際開的檔名，與 `?`/`%3F` 有關 | Filename Confusion | [Ch 12](./12-filename-confusion.md) |
| 開檔跳出 DocumentRoot、可達 `/usr/share` 或 symlink 目標 | DocumentRoot Confusion | [Ch 13](./13-documentroot-confusion.md) |
| 動態檔以原始碼回傳、或回應型別決定了執行者 | Handler Confusion | [Ch 14](./14-handler-confusion.md) |
| CGI 回應標頭影響了內部路由/出站連線 | CGI local redirect | [Ch 15](./15-cgi-local-redirect-ssrf.md) |

## Step 5：修補（升級 + 設定強化 checklist）

```text
[ ] 升級 httpd ≥ 2.4.60；同步更新 ModSecurity
[ ] <Directory /> 設 Require all denied，移除 FollowSymLinks
[ ] 僅對必要目錄逐一開放；不對 /usr/share 等系統目錄開 Require all granted
[ ] URL 層存取控制用 <Location>，必要時 <Files>+<Location> 併用、預設拒絕
[ ] 不把未正規化的使用者輸入接進 RewriteRule 替換式
[ ] 動態內容用 SetHandler 明確綁定，不依賴 AddType fallback
[ ] 關閉用不到的模組（特別是非必要的 proxy handler）
[ ] CGI/應用嚴格驗證寫入回應標頭的值（禁 CR/LF）
[ ] 秘密移出 Web 可達路徑與原始碼；egress filtering + 雲端 IMDSv2
[ ] 移除無用的 web 套件（減少 local gadget）
```

## Step 6：驗證修補

把 Step 3 的 `detect_divergence.py` 當成**回歸測試**：升級與強化後，對同一組探針重跑，所有路由應回 `CONSISTENT`。把它放進 CI，之後任何設定變更都會自動重檢。

```text
route=/user/<probe>   authz_sees="profile"  exec_opens="profile"  => CONSISTENT
route=/admin.php<probe> authz="checked"      exec="checked"        => CONSISTENT
```

這就是防守方要的終局：不是「我打不進去了」，而是「兩個視角對每一條路由都一致，而且有自動測試守著」。

## 踩雷集錦

1. **把「偵測」做成「攻擊」**：你要的是量測兩視角是否一致，不是把分歧推到 RCE。分歧本身就是可報告的發現。
2. **在已修補主機上找不到分歧就以為自己做錯**：那正是升級有效的證據；要觀察修補前行為得用隔離的舊版靶。
3. **修完不留回歸測試**：confusion 常因日後一次設定改動復活；把差分探針放 CI 才真的守得住。
4. **對外開著舊版靶做實驗**：一定用 `--internal` 網路、不發佈對外埠。

## 本章重點整理

- 防守工作迴圈：隔離重建 → 點亮可見性 → 量測兩視角分歧 → 歸類 → 升級+強化 → 回歸驗證。
- 偵測核心是「授權視角 vs 執行視角是否指向同一資源」，分歧即發現，不需推進成攻擊。
- 修補是一張升級 + 設定強化 checklist；把差分探針留成 CI 回歸測試才持久。

## 自我檢核

- [ ] 能把 Ch 12–15 的現象對應到「授權視角 vs 執行視角分歧」這一個共同判準
- [ ] 說得出為什麼在已修補主機上觀察不到分歧，以及這代表什麼
- [ ] 能寫出升級 + 設定強化 checklist 的至少六項
- [ ] 知道怎麼把偵測探針變成持續守護的 CI 回歸測試

## 延伸閱讀

- **[Confusion Attacks（DEVCORE）](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai
  - **讀哪裡**：各分類的 PoC 段落，用來理解「分歧推到底會是什麼影響」，以校準你的影響評估
  - **和本章的關聯**：本章的偵測歸類對應它的三大分類
- **[Apache 2.4 security advisories](https://httpd.apache.org/security/vulnerabilities_24.html)**
  - **讀哪裡**：2.4.60 批次條目，確認你的版本與修補邊界
  - **前提**：排修補優先序時對照
- **[Apache 官方 — Security Tips](https://httpd.apache.org/docs/2.4/misc/security_tips.html)**
  - **讀哪裡**：`Options`、`Require`、預設拒絕的建議
  - **和本章的關聯**：本章強化 checklist 的官方依據

Part 2 到此。我們看到「共用可變請求狀態 + 模組各自解讀」如何在伺服器內部製造歧義，也建立了「量測兩視角一致性」的防守判準。下一個 Part 把鏡頭拉到更底層、也更通用的地方：路徑與 URL 本身的解析差異。

→ [Ch 17 路徑正規化：.. 、符號連結、UNC、裝置名](./17-path-normalization.md)
