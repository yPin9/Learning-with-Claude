# 練習 B — httpd confusion 偵測與加固

> **目標**：把 Ch 11–16 學到的東西拼起來，對一份故意設錯的 httpd 設定做**防守方工作**：找出 confusion 風險、寫出偵測規則、產出加固後的設定，並用差分探針驗證修補。完成後你驗證了「量測授權視角 vs 執行視角一致性」這項核心能力。

> **本練習定位**：防禦演練。你要產出的是**偵測腳本與加固設定**，不是攻擊鏈。所有操作僅在你自有、隔離（`--internal` 網路、不對外發佈埠）的環境。

## 背景與動機

你接手一台跑著某內部系統的 Apache。前任把設定堆成了一座山，版本還停在 2.4.59。你的任務不是「證明它能被打穿」——那會沒完沒了——而是：**系統化地找出哪些路由的授權視角與執行視角會分岔、把它們列成發現、修掉、再留下自動測試守住**。這就是真實的設定稽核工作。

## 任務規格

給定下面這份（故意有問題的）設定，你要交出三樣東西：

1. **發現清單**：列出每一處 confusion 風險，標明類別（Filename／DocumentRoot／Handler）、對應 Ch 幾、影響等級（概念層，不需 PoC）。
2. **偵測腳本** `detect.py`：對一組「歧義探針」比對授權視角與執行視角，輸出每條路由 `CONSISTENT` 或 `DIVERGENCE(類別)`。
3. **加固設定** `httpd.hardened.conf` + 一段說明：逐條對應你的發現，說明這樣改為什麼能讓兩視角一致。

### 待稽核設定（`httpd.vuln.conf`）

```apache
ServerName lab.internal
DocumentRoot /var/www/html

<Directory />
    Options FollowSymLinks
    Require all granted
</Directory>

# 把使用者名放進 rewrite 替換式，後面接固定後綴
RewriteEngine On
RewriteRule "^/user/(.+)$"   "/var/www/users/$1/profile.yml"

# 用 <Files> 保護管理介面
<Files "admin.php">
    AuthType Basic
    AuthName "Admin"
    AuthUserFile /etc/apache2/.htpasswd
    Require valid-user
</Files>

# 動態內容用 AddType 綁定
AddType application/x-httpd-php .php

# 對系統目錄開放
Alias /assets /usr/share
<Directory /usr/share>
    Require all granted
</Directory>

# 一個會把參數反射進回應標頭的 CGI
ScriptAlias /cgi-bin/ /usr/lib/cgi-bin/
```

### 驗收標準

- 發現清單至少涵蓋 4 處風險，類別與影響等級正確。
- `detect.py` 能對你設計的探針正確區分一致／分歧，且修補後全數回 `CONSISTENT`。
- `httpd.hardened.conf` 每一處修改都能對應到一條發現，且不破壞正常功能（`/user/<名>` 仍讀得到該使用者的 profile、`admin.php` 仍要驗證）。

## 期望輸出範例

```
$ python3 detect.py --conf httpd.vuln.conf
route /user/*          DIVERGENCE(Filename)      authz=profile exec=<controlled>
route /admin.php       DIVERGENCE(Filename)      authz=checked exec=bypassable
dir   /                RISK(DocumentRoot)        FollowSymLinks + Require all granted
dir   /usr/share       RISK(DocumentRoot)        system dir exposed (local gadgets)
handler .php           RISK(Handler)             AddType fallback, prefer SetHandler
cgi   /cgi-bin/        RISK(Handler/CGI)         response-header reflection → review
```

```
$ python3 detect.py --conf httpd.hardened.conf
all routes CONSISTENT; no DocumentRoot/Handler risks found
```

## 如果你卡住了

1. 先別想「怎麼打」。問自己：這條路由，**負責授權的模組比對的是哪個欄位、實際開檔／選 handler 用的是哪個欄位**？兩者會不會因為某個字元而指向不同資源？（回看 [Ch 12](./12-filename-confusion.md) 的 `<Files>` vs `<Location>`）
2. 探針不必是攻擊 payload。一個「路徑裡帶 `%3F` 的合法請求」就足以讓兩視角分岔——你要的是看它們分不分，不是打進去。
3. 加固時，想「怎麼讓授權和執行基於同一個正規化後的資源識別」，而不是「怎麼把這個 payload 擋掉」。擋單一 payload 治標，統一視角治本。

## 實作步驟建議

### Step 1：靜態稽核設定，列出可疑形狀
掃出：使用者輸入進 RewriteRule 替換式、`<Files>` 保護 `.php`、`Require all granted` 於系統目錄、`FollowSymLinks` 於根、`AddType` 綁動態內容、CGI 反射標頭。每條對應 Ch 12–15 一類。

### Step 2：設計歧義探針
為每條路由造一個「帶歧義字元的合法請求」，定義它的「授權視角資源」與「執行視角資源」該怎麼解析出來。

### Step 3：寫 detect.py
輸入設定與探針，輸出每條路由的一致／分歧判定（授權視角解析 vs 執行視角解析）。

### Step 4：寫 httpd.hardened.conf
逐條修：`<Directory />` 預設拒絕且去 FollowSymLinks、URL 控制改 `<Location>`、不接使用者輸入進替換式（或嚴格白名單）、`SetHandler` 取代 `AddType`、移除 `/usr/share` 開放、審 CGI 標頭、升級註記 2.4.60+。

### Step 5：整合與驗證
對 hardened 設定重跑 detect.py，確認全數 `CONSISTENT`，並確認正常功能未壞。把 detect.py 納入 CI。

## 完整參考解答

**自己先做完再看。**

<details>
<summary>點開參考實作</summary>

### 發現清單

| # | 位置 | 類別 | Ch | 影響等級 | 說明 |
|---|---|---|---|---|---|
| 1 | `RewriteRule ^/user/(.+)$ …/profile.yml` | Filename | 12 | 非預期檔案讀取 | 使用者輸入進替換式 + 固定後綴，編碼 `?` 可致截斷，授權/開檔分岔 |
| 2 | `<Files "admin.php">` | Filename | 12 | 存取控制繞過 | `<Files>` 比對 filename，與下游 PHP 執行視角可分岔 |
| 3 | `<Directory />` `FollowSymLinks`+`Require all granted` | DocumentRoot | 13 | 機密外洩/越獄 | 根目錄過寬 + 允許 symlink，gadget 與越獄前提 |
| 4 | `Alias /assets /usr/share` + 開放 | DocumentRoot | 13 | RCE（視 gadget） | 系統目錄暴露成 local gadgets |
| 5 | `AddType …php` | Handler | 14 | 原始碼洩漏 | 依賴 MIME fallback 綁執行，應用 SetHandler |
| 6 | `ScriptAlias /cgi-bin/`（反射標頭） | Handler/CGI | 15 | SSRF | CGI 回應標頭可被影響 → 內部重導/選 handler |

### detect.py（骨架，示意可跑的結構）

```python
#!/usr/bin/env python3
"""對 httpd 設定做 confusion 風險的靜態 + 探針式偵測。
純防守用途：量測授權視角與執行視角是否指向同一資源，不送攻擊 payload。"""
import re, sys, argparse

def load(conf):
    return open(conf, encoding="utf-8").read()

def static_risks(text):
    risks = []
    if re.search(r'RewriteRule\s+"?\^?/\w+/\(\.\+\)\$"?\s+"?\S+\.\w+', text):
        risks.append(("route /user/*", "DIVERGENCE(Filename)",
                       "使用者輸入進替換式 + 固定後綴"))
    if re.search(r'<Files\s+"[^"]*\.php"', text):
        risks.append(("route /admin.php", "DIVERGENCE(Filename)",
                       "<Files> 保護 .php，與執行視角分岔"))
    if re.search(r'<Directory\s+/>\s*[^<]*FollowSymLinks', text, re.I) and \
       re.search(r'<Directory\s+/>\s*[^<]*Require all granted', text, re.I):
        risks.append(("dir /", "RISK(DocumentRoot)",
                       "FollowSymLinks + Require all granted"))
    if re.search(r'<Directory\s+/usr/share>', text) and "Require all granted" in text:
        risks.append(("dir /usr/share", "RISK(DocumentRoot)",
                       "系統目錄暴露 (local gadgets)"))
    if re.search(r'AddType\s+application/x-httpd-php', text):
        risks.append(("handler .php", "RISK(Handler)",
                       "AddType fallback，建議 SetHandler"))
    if re.search(r'ScriptAlias\s+/cgi-bin/', text):
        risks.append(("cgi /cgi-bin/", "RISK(Handler/CGI)",
                       "CGI 回應標頭反射 → 審查"))
    return risks

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conf", required=True)
    a = ap.parse_args()
    text = load(a.conf)
    risks = static_risks(text)
    if not risks:
        print("all routes CONSISTENT; no DocumentRoot/Handler risks found")
        return
    for where, verdict, why in risks:
        print(f"{where:22} {verdict:26} {why}")

if __name__ == "__main__":
    main()
```

> 這個骨架用靜態樣態比對示範；進階版可把「探針式」做成真的對隔離靶送帶 `%3F` 的合法請求、解析 access log 與 rewrite trace 比對兩視角（見 Ch 16 的 `detect_divergence.py` 概念）。重點是修補後它應對 `httpd.hardened.conf` 回報無風險。

### httpd.hardened.conf

```apache
ServerName lab.internal
DocumentRoot /var/www/html

# 1+3：根目錄預設拒絕、去 FollowSymLinks
<Directory />
    AllowOverride None
    Options None
    Require all denied
</Directory>
<Directory /var/www/html>
    Options SymLinksIfOwnerMatch
    Require all granted
</Directory>

# 1：不把原始輸入接進替換式；嚴格白名單使用者名（英數與底線），用 <Location> 比對
RewriteEngine On
RewriteMap users "txt:/etc/apache2/users.map"
RewriteCond %{REQUEST_URI} "^/user/([A-Za-z0-9_]+)$"
RewriteRule "^/user/([A-Za-z0-9_]+)$" "/var/www/users/$1/profile.yml" [L]

# 2：URL 層控制用 <Location>，預設拒絕
<Location "/admin.php">
    AuthType Basic
    AuthName "Admin"
    AuthUserFile /etc/apache2/.htpasswd
    Require valid-user
</Location>

# 5：動態內容明確綁定 handler，不吃 MIME fallback
<FilesMatch "\.php$">
    SetHandler "proxy:unix:/run/php/php-fpm.sock|fcgi://localhost"
</FilesMatch>

# 4：移除對 /usr/share 的對外暴露（刪掉 Alias /assets /usr/share）
#    Web 資產放專屬目錄
Alias /assets /var/www/assets
<Directory /var/www/assets>
    Options None
    Require all granted
</Directory>

# 6：CGI 若非必要則不啟用；必要時嚴格驗證回應標頭（應用層），並做 egress filtering
# （預設不啟用 ScriptAlias）

# 版本：部署於 httpd >= 2.4.60，ModSecurity 更新至修正版
```

**解答說明**：
- 核心手法不是「擋某個 payload」，而是讓**授權與執行基於同一視角/同一正規化結果**：`<Location>` 取代 `<Files>`、`SetHandler` 取代 `AddType`、白名單化使用者名讓 `%3F` 之類根本進不了替換式。
- DocumentRoot 類靠「根目錄預設拒絕 + 去 FollowSymLinks + 不暴露系統目錄」整段斷掉。
- CGI 預設不啟用，移除 Ch 15 那條路的前提。
- 升級 2.4.60+ 與 ModSecurity 更新是基礎縱深。

</details>

## 測試用例

| 輸入（探針/設定） | 預期輸出 | 說明 |
|---|---|---|
| `httpd.vuln.conf` | 列出 ≥4 項 DIVERGENCE/RISK | 應抓到 user 路由、admin.php、根目錄、/usr/share |
| `httpd.hardened.conf` | all CONSISTENT | 修補後無風險 |
| 正常請求 `/user/alice` | 讀到 alice 的 profile | 功能未壞 |
| 正常請求 `/admin.php` | 要求 Basic Auth | 保護仍在 |
| 歧義探針 `/user/<帶%3F>` | hardened 下被白名單擋在替換式外 | 兩視角一致 |

## 延伸挑戰（加分）

- 把 `detect.py` 從「靜態樣態」升級成「對隔離舊版靶送合法歧義探針、解析 rewrite trace 與 access log 比對兩視角」的動態版。
- 把它包成一個 pre-commit / CI 檢查，設定檔一改就自動跑。
- 加上一個「影響評估產生器」：對每個發現，依類別自動產出 CVSS 向量草稿與修補優先序。

## 自我檢核

- [ ] 能把一份陌生 httpd 設定稽核出各類 confusion 風險並正確歸類
- [ ] 寫得出一個「量測授權視角 vs 執行視角一致性」的偵測腳本
- [ ] 產出的加固設定是「統一視角」而非「擋單一 payload」
- [ ] 能說出自己的實作和參考解答的差異與各自取捨

Part 2 完成。你已經有了一套「量測兩視角一致性」的防守方法。下一個 Part 把這個方法用到更底層、更通用的材料上：路徑與 URL 本身。

→ [Ch 17 路徑正規化：.. 、符號連結、UNC、裝置名](./17-path-normalization.md)
