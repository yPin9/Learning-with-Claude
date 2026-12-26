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

## Step 3a：靜態稽核設定（不連線就能做的第一道偵測）

在碰靶之前，先用靜態分析把「容易造成 confusion 的設定形狀」撈出來——這道不需要任何網路活動、可以放進 CI、對線上主機也安全（它只讀設定文字）。下面這支稽核器把 Ch 12–15 描述的危險樣態編成六條規則，每條對應一個章節；它**不送請求、不重現攻擊**，只標出「這裡的授權視角和執行視角有分岔的體質」。

```python
#!/usr/bin/env python3
"""httpd_confusion_audit.py — 靜態稽核 httpd 設定裡容易造成 Confusion Attacks
的危險樣態。純文字分析，不連線、不送請求、不重現攻擊。
用法:  python httpd_confusion_audit.py <conf> [<conf> ...]"""
import re, sys

SYS_DIRS = ("/usr/share", "/usr/lib", "/usr/local/share", "/opt", "/var/lib")
def _lines(t): return t.splitlines()

def rule_rewrite_userinput(text):          # CA-01 Filename：反向引用 + 固定後綴 → 可被 %3F 截斷
    hits = []
    for i, ln in enumerate(_lines(text), 1):
        m = re.search(r'^\s*RewriteRule\s+\S+\s+(\S+)', ln, re.I)
        if m and re.search(r'\$\d', m.group(1)) and re.search(r'\.\w+\s*$|/[^/$]+\s*$', m.group(1)):
            hits.append(i)
    return hits

def rule_require_granted_sysdir(text):     # CA-02 DocumentRoot：系統目錄開 Require all granted
    hits, cur = [], None
    for i, ln in enumerate(_lines(text), 1):
        m = re.search(r'<Directory\s+"?([^">]+)"?\s*>', ln, re.I)
        if m: cur = m.group(1)
        elif re.search(r'</Directory>', ln, re.I): cur = None
        elif cur and re.search(r'^\s*Require\s+all\s+granted', ln, re.I) \
                and any(cur.startswith(d) for d in SYS_DIRS):
            hits.append(i)
    return hits

def rule_followsymlinks_root(text):        # CA-03 DocumentRoot：根目錄帶 FollowSymLinks
    hits, in_root = [], False
    for i, ln in enumerate(_lines(text), 1):
        if re.search(r'<Directory\s+"?/"?\s*>', ln, re.I): in_root = True
        elif re.search(r'</Directory>', ln, re.I): in_root = False
        elif in_root and re.search(r'^\s*Options\b.*\bFollowSymLinks\b', ln, re.I) \
                and not re.search(r'SymLinksIfOwnerMatch', ln, re.I):
            hits.append(i)
    return hits

def rule_files_protect_php(text):          # CA-04 Filename：<Files .php> 做授權（非 SetHandler 路由）
    hits, open_line, buf = [], 0, []
    for i, ln in enumerate(_lines(text), 1):
        if re.search(r'<Files(?:Match)?\s+"?[^">]*\.php', ln, re.I):
            open_line, buf = i, []
        elif open_line and re.search(r'</Files(?:Match)?>', ln, re.I):
            block = "\n".join(buf)
            if re.search(r'\b(Require|Allow|Deny|AuthType)\b', block, re.I) \
                    and not re.search(r'\bSetHandler\b', block, re.I):
                hits.append(open_line)
            open_line = 0
        elif open_line:
            buf.append(ln)
    return hits

def rule_addtype_without_sethandler(text): # CA-05 Handler：AddType 綁 PHP 但無 SetHandler
    at = [i for i, ln in enumerate(_lines(text), 1)
          if re.search(r'^\s*AddType\s+application/x-httpd-php', ln, re.I)]
    return at if (at and not re.search(r'^\s*SetHandler\b', text, re.I | re.M)) else []

def rule_version_gate(text):               # CA-06 資訊：未標示 >= 2.4.60
    return [] if re.search(r'2\.4\.(6[0-9]|[7-9]\d|\d{3})', text) else [0]

RULES = [
    ("CA-01","Filename Confusion","Ch12","RewriteRule 含使用者反向引用且接固定後綴，易被 %3F 截斷",rule_rewrite_userinput),
    ("CA-02","DocumentRoot Confusion","Ch13","對系統目錄開 Require all granted，暴露 local gadgets",rule_require_granted_sysdir),
    ("CA-03","DocumentRoot Confusion","Ch13","根目錄帶 FollowSymLinks，可被 symlink 越獄",rule_followsymlinks_root),
    ("CA-04","Filename Confusion","Ch12","用 <Files> 對 .php 做授權，與 FPM 執行視角易分岔",rule_files_protect_php),
    ("CA-05","Handler Confusion","Ch14","AddType 綁 PHP 但無 SetHandler，吃 content_type fallback",rule_addtype_without_sethandler),
    ("CA-06","版本盤點","Ch16","設定未標示 httpd >= 2.4.60，請確認版本是否已修補",rule_version_gate),
]
SEV = {"CA-01":"HIGH","CA-02":"HIGH","CA-03":"HIGH","CA-04":"MED","CA-05":"MED","CA-06":"INFO"}

def audit(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    out = [(SEV[r], r, cat, ch, ln, desc)
           for r, cat, ch, desc, fn in RULES for ln in fn(text)]
    order = {"HIGH":0, "MED":1, "INFO":2}
    out.sort(key=lambda f: (order[f[0]], f[1], f[4]))
    return out

def main(argv):
    if len(argv) < 2: print(__doc__); return 2
    rc = 0
    for path in argv[1:]:
        print(f"== {path} ==")
        fs = audit(path)
        if not fs: print("  no confusion-prone patterns found")
        for sev, rid, cat, ch, ln, desc in fs:
            where = f"line {ln}" if ln else "whole-file"
            print(f"  [{sev:4}] {rid} {cat} ({ch}) {where}: {desc}")
            if sev == "HIGH": rc = 1
        print()
    return rc

if __name__ == "__main__":
    sys.exit(main(sys.argv))
```

餵它一份刻意脆弱的設定（`sample-vuln.conf`：根目錄開 `FollowSymLinks`、對 `/usr/share` 開 `Require all granted`、`RewriteRule` 把 `$1` 接上 `.yml` 後綴、用 `<Files "admin.php">` 做授權、`AddType` 綁 PHP 卻無 `SetHandler`）與一份照 checklist 收緊過的 `good.conf`，**實際輸出**：

```text
== sample-vuln.conf ==
  [HIGH] CA-01 Filename Confusion (Ch12) line 15: RewriteRule 含使用者反向引用且接固定後綴，易被 %3F 截斷
  [HIGH] CA-02 DocumentRoot Confusion (Ch13) line 11: 對系統目錄開 Require all granted，暴露 local gadgets
  [HIGH] CA-03 DocumentRoot Confusion (Ch13) line 5: 根目錄帶 FollowSymLinks，可被 symlink 越獄
  [MED ] CA-04 Filename Confusion (Ch12) line 17: 用 <Files> 對 .php 做授權，與 FPM 執行視角易分岔
  [MED ] CA-05 Handler Confusion (Ch14) line 21: AddType 綁 PHP 但無 SetHandler，吃 content_type fallback
  [INFO] CA-06 版本盤點 (Ch16) whole-file: 設定未標示 httpd >= 2.4.60，請確認版本是否已修補

== good.conf ==
  [HIGH] CA-01 Filename Confusion (Ch12) line 8: RewriteRule 含使用者反向引用且接固定後綴，易被 %3F 截斷
  [INFO] CA-06 版本盤點 (Ch16) whole-file: 設定未標示 httpd >= 2.4.60，請確認版本是否已修補
```

**怎麼讀這份輸出——三級分流。** `sample-vuln.conf` 的三個 HIGH 正中 Ch 13 的兩個要害（symlink、系統目錄授權）與 Ch 12 的截斷體質，兩個 MED 點出 `<Files>` 授權與 `AddType` fallback——這正是人工該優先處理的清單。

值得玩味的是 `good.conf`：它已經收緊過，卻仍冒出一個 CA-01。這**不是**工具壞了，是啟發式稽核的常態——它標「體質」，由人做最後判定：`good.conf` 那條規則是 `RewriteRule "^/u/([0-9]+)$" ".../$1/profile"`，捕捉群是 `[0-9]+`，編碼過的 `?`（`%3F`）根本進不了純數字捕捉，所以人工可把它從 HIGH **降級**為「低風險、保留觀察」。CA-06 則是資訊性的——在設定裡補一行「已確認 2.4.62」的註記就會消失。**這就是靜態稽核的正確用法：工具負責「不漏」，人負責「不誤判」**；兩個 false-positive 友善的降級，勝過一個漏掉的 symlink。

> 把這支稽核器的 exit code 接進 CI（有 HIGH 就回非零），每次改 httpd 設定都先過一遍——這是把 Part 2 的知識沉澱成持續防護最省力的一步。

## Step 3b：量測兩個視角是否一致（執行期偵測）

靜態稽核撈出「體質」，但有些分歧只在請求真的流過管線時才現形。在隔離靶上，對同一條路由比對兩個問題的答案：

- **授權視角**：存取控制模組（`<Files>`／`<Location>`／`Require`）認為這個請求指向哪個資源？
- **執行視角**：最後實際開檔／交給哪個 handler 的是哪個資源？

用本課的 differ.py 思路把它自動化（純觀察，不送攻擊 payload，只送「帶有歧義字元的合法請求」並看兩視角是否分岔）：

```python
# detect_divergence.py（骨架）— 對一組「歧義探針」比對授權視角與執行視角
# 探針：路徑中帶 %3F / %2F 等編碼字元的合法請求
# 授權視角：從 access log / rewrite trace 解析存取控制比對的資源名
# 執行視角：從 rewrite trace 末端解析最終 filename / handler
# 兩者不一致 → 標記此路由為「confusion 風險」
```

示意輸出（在舊版靶上觀察到分歧時的形狀；在已修補主機上這裡會是 `CONSISTENT`）：

```text
route=/user/<probe>   authz_sees="profile"   exec_opens="<probe>"   => DIVERGENCE (Filename)   （示意）
route=/admin.php<probe> authz="checked"       exec_handler=php-fpm   => DIVERGENCE (Filename)   （示意）
```

看到 `DIVERGENCE`，你就有了一個具體、可報告的發現，且已經歸好類——不需要也不應該把它推進成攻擊。靜態（Step 3a）與執行期（Step 3b）互補：前者快、可對線上與 CI 跑、但會過報；後者準、能看到真實管線行為、但需要隔離靶。兩者都回「乾淨」才算這條路由安全。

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

把 Step 3 的兩道都當成**回歸測試**：靜態的 `httpd_confusion_audit.py` 對強化後的設定重跑，HIGH 應歸零（剩下的 MED/INFO 逐一分流或加註記清掉）；執行期的 `detect_divergence.py` 對同一組探針重跑，所有路由應回 `CONSISTENT`。兩者都放進 CI，之後任何設定變更都會自動重檢。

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
- 偵測兩道互補：靜態 `httpd_confusion_audit.py`（不連線、可 CI、會過報，六條規則對應 Ch 12–15）＋執行期差分探針（準、需隔離靶）。核心判準都是「授權視角 vs 執行視角是否指向同一資源」，分歧即發現，不需推進成攻擊。
- 靜態稽核的正確用法：工具負責不漏、人負責不誤判；`good.conf` 仍冒 CA-01 正是「啟發式過報、人工降級」的常態。
- 修補是一張升級 + 設定強化 checklist；把兩道偵測都留成 CI 回歸測試才持久。

## 自我檢核

- [ ] 能把 Ch 12–15 的現象對應到「授權視角 vs 執行視角分歧」這一個共同判準
- [ ] 說得出靜態稽核與執行期差分各自的強項與盲點，為什麼要兩道併用
- [ ] 能解釋 `good.conf` 為何仍冒出 CA-01，以及人工該怎麼分流它
- [ ] 說得出為什麼在已修補主機上觀察不到分歧，以及這代表什麼
- [ ] 能寫出升級 + 設定強化 checklist 的至少六項
- [ ] 知道怎麼把兩道偵測變成持續守護的 CI 回歸測試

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
