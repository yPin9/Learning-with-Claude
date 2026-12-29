# Ch 17 — 路徑正規化：`..`、符號連結、UNC、裝置名

> **目標**：搞懂「一段路徑字串，兩個正規化器（normalizer）會折成不同結果」這件事怎麼發生——`..`、`.`、多重斜線、符號連結（symlink）、Windows UNC（`\\`）、裝置名（`CON`/`NUL`/`\\?\`）、大小寫、尾端點與空白——並學會用差分測試把分歧抓出來，收在「正規化後再比對白名單」這條能擋住 path traversal 的偵測與修補上。

> **環境**：Python 3.13（`posixpath` / `ntpath` / `pathlib` 都在標準庫），Windows 11（ACP 950）本機跑 `ntpath`；符號連結實測在 WSL2 Ubuntu 22.04 的 Docker／本機檔案系統上跑。

## 為什麼需要這個？

Part 2 我們看了 Apache 各模組對 `r->filename` 各說各話。路徑的問題比那更基礎：**「路徑」根本不是一種格式，而是一族互不相容的格式。** POSIX 路徑用 `/`、Windows 路徑用 `\` 也吃 `/`、UNC 用 `\\`、Win32 還有一套 `\\?\` 的「原樣路徑」規則，而符號連結讓「同一個字串」在不同時間點指向不同檔案。

幾乎每個需要做存取控制的系統，都在某一層把使用者給的路徑「正規化」成一個標準形式，再拿去比對白名單（「必須在 `/var/www/` 底下」）。問題是：**做檢查的正規化器，和真正開檔案的那一層，常常不是同一套規則。** 檢查那層把 `foo/../bar` 折成 `/var/www/bar`（通過），開檔那層卻因為中間有個 symlink 而跑到 `/etc`。這就是 path traversal 的骨架——它不是「字串裡有 `..`」這麼膚淺，而是「兩個路徑解讀之間有縫」。

這一章不教你怎麼穿越某個特定目標，而是教你**看出哪裡有兩套路徑解讀、用差分測試把它們的分歧列出來、再決定該在哪一層做唯一一次權威正規化**。

這套視角為什麼重要？因為路徑幾乎無所不在：靜態檔服務、檔案上傳、模板引擎的 include、壓縮檔解壓（Zip Slip）、容器掛載、Git 的 `.git/` 保護——任何一處「把使用者給的字串當路徑用」的地方，只要檢查和使用分屬不同正規化規則，就是一條潛在的縫。學會這一章的找法，你就能對著自己負責的系統逐點問：「這個路徑，誰在檢查、誰在開檔、它們用同一套規則嗎？」

## 先建立直覺

把路徑想成一串「導航指令」，正規化就是「照指令走一遍、算出最後站在哪」。麻煩在於：不同的人拿到同一串指令，會走到不同地方。

```text
   使用者給的字串
   "/app/static/..\..\secret"
            │
      ┌─────┴─────────────────────────┐
      ▼                               ▼
  POSIX 解讀                      Windows 解讀
  「\ 是普通字元」                 「\ 和 / 都是分隔符」
  整段沒有 ..，                    看到兩個 ..，往上爬兩層
  停在 /app/static/..\..\secret    爬出 static，停在 /secret
      │                               │
      ▼                               ▼
  「還在 /app 底下，放行」           「跑到根目錄的 secret 了」
            └──────── 分歧 ──────────┘
     做檢查的用 POSIX 解讀 → 放行
     開檔案的用 Windows 解讀 → 讀到不該讀的
```

分歧不在「哪個解讀對」——兩個在各自的作業系統上都對。漏洞在於**一個系統裡同時住著兩種解讀，而檢查和執行分屬不同隊**。

這和前兩個 Part 的骨架一模一樣：Part 1 是「編碼轉換」造出歧義、Part 2 是「各模組對 `r->filename` 各說各話」，這裡是「各正規化器對同一段路徑各折各的」。換的只是舞台，核心永遠是那句——**同一份輸入，兩個元件理解成不一樣的東西**。你在這一章練的找法，等到 Ch 18 的 URL、Part 4 的 XML 一樣能用。

> 如果你對「轉換邊界 vs 信任邊界」這組概念還不熟，先回看 [Ch 4 — 攻擊者心智模型](./04-attacker-mental-model.md) 的「找錯位」一節。本章全程都在找「正規化這個轉換」和「白名單這個信任決策」之間的縫。

## 核心概念：同一段路徑，三個正規化器

我們直接用 [Ch 3](./03-parser-differential-theory.md) 的差分骨架，把路徑正規化做成可比較的函式。Python 標準庫剛好給了我們兩個「真的」正規化器——`posixpath.normpath`（POSIX 規則）和 `ntpath.normpath`（Windows 規則）——再加一個常見的手寫 naive 版，三方並排。用這三個最大的好處是：它們是**同一個 Python 行程裡就能跑的真實實作**，不需要起兩個作業系統，就能把「POSIX 機器怎麼看」和「Windows 機器怎麼看」擺在同一張表上對照——而跨平台正是真實系統最常發生路徑分歧的地方。

```python
# ch17_path.py
import posixpath, ntpath

def naive_norm(p):
    # 很多人會這樣手寫：把 \ 當成 /，折 ..、去 .
    parts = []
    for seg in p.replace("\\", "/").split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts:
                parts.pop()
            continue
        parts.append(seg)
    return "/" + "/".join(parts)

parsers = {
    "posixpath.normpath": posixpath.normpath,
    "ntpath.normpath":    ntpath.normpath,
    "naive":              naive_norm,
}

def differential(payload, parsers):
    results = {}
    for name, fn in parsers.items():
        try:
            results[name] = fn(payload)
        except Exception as e:
            results[name] = "<err:%s>" % type(e).__name__
    distinct = set(results.values())
    return results, (len(distinct) > 1)   # True = 有分歧 = 可疑
```

`differential` 的回傳沿用 [Ch 0](./00-environment-setup.md) 的骨架：用 `distinct` 集合大小判斷，大於 1 就代表至少有兩個陣營，天然支援三方以上比對。跑幾個典型輸入，**真實輸出**（Python 3.13，Windows 本機）：

```text
'/var/www/../../etc/passwd'
   posixpath.normpath   -> '/etc/passwd'
   ntpath.normpath      -> '\\etc\\passwd'
   naive                -> '/etc/passwd'
   => 分歧

'/app/static/..\\..\\secret'
   posixpath.normpath   -> '/app/static/..\\..\\secret'
   ntpath.normpath      -> '\\secret'
   naive                -> '/secret'
   => 分歧

'C:\\inetpub\\..\\windows'
   posixpath.normpath   -> 'C:\\inetpub\\..\\windows'
   ntpath.normpath      -> 'C:\\windows'
   naive                -> '/C:/windows'
   => 分歧

'....//....//etc'
   posixpath.normpath   -> '..../..../etc'
   ntpath.normpath      -> '....\\....\\etc'
   naive                -> '/..../..../etc'
   => 分歧
```

逐行讀這幾組分歧，每一組都是一個真實世界踩過的坑：

- `/app/static/..\..\secret`：**這是最乾淨的一刀。** `posixpath` 把 `\` 當成檔名裡的普通字元，整段沒有任何 `..` 分隔符，於是它認為路徑**沒有往上爬**、還原封不動停在 `static` 底下。`ntpath` 把 `\` 當分隔符，看到兩個 `..`，爬出 `static` 跑到 `/secret`。一個 Linux 上跑的 web 應用若用 `posixpath`（或等效的純 POSIX 邏輯）做「必須在 static 下」的檢查，卻把路徑交給一個會吃 `\` 的下游（某些 SMB client、某些跨平台函式庫、或 Windows 後端），縫就開在這裡。
- `/var/www/../../etc/passwd`：posixpath 折成 `/etc/passwd`、ntpath 折成 `\etc\passwd`——**分隔符方向不同**，如果你拿折完的字串去跟白名單字面比對（`startswith("/var/www")`），兩邊都不會過，但如果後續還有一層會把 `\` 轉回 `/`，就可能被救回來。
- `....//....//etc`：`....` 不是 `..`，所以三個正規化器都**不**把它當上爬指令——但很多手寫過濾器會「把 `..` 刪掉」而不是「把 `..` 當分隔」，`....` 被刪掉中間的 `..` 之後就變成 `../`，這就是經典的「刪 `..` 反而造出 `..`」。這組之所以三方都「沒折」，正好提醒你：**危險的不是這一步，是下游某個會二次處理的環節。**

naive 版那個多出來的開頭 `/` 和把 `\` 無條件轉 `/` 的行為，正是真實程式裡最常見的手寫錯誤——它和兩個「正式」正規化器**全都對不上**。

再看兩組看似人畜無害、卻最常被白名單字串比對漏掉的輸入：

```text
'foo//bar///baz'
   posixpath.normpath   -> 'foo/bar/baz'
   ntpath.normpath      -> 'foo\\bar\\baz'
   naive                -> '/foo/bar/baz'
   => 分歧

'foo/bar/'
   posixpath.normpath   -> 'foo/bar'
   ntpath.normpath      -> 'foo\\bar'
   naive                -> '/foo/bar'
   => 分歧
```

- **多重斜線** `foo//bar///baz`：兩個正式正規化器把連續斜線壓成單一分隔符，naive 版（因為先 split 再 join）也壓掉了，但**方向和前綴三方不一致**。真實系統裡的分歧更兇——有的 HTTP 框架把 `//` 當「空的路徑片段」（於是 `/a//..` 的 `..` 只折掉那個空片段、`a` 留著），有的直接壓掉。這決定了 `..` 到底往上折幾層。
- **尾端斜線** `foo/bar/`：正規化器把它剝掉，但在路由層 `foo/bar` 和 `foo/bar/` 可能對應不同 handler（一個靜態檔、一個目錄列表）。檢查器正規化掉尾斜線、路由器沒有，兩者對「這是哪個資源」分歧。

這些都不是「哪個對」的問題——是「你的系統裡有幾套規則、它們在哪個輸入上分家」的問題。差分測試的價值就在把這條分裂線**自動列出來**，而不是靠你一個一個想。

把上面幾組並起來看，會發現一個規律：**真正危險的輸入，往往是讓「兩個都對的正規化器」分家的那些，而不是明顯畸形的字串。** `../../etc/passwd` 這種直白的 traversal 現在幾乎每個框架都擋；會漏的是 `..\..\secret`（分隔符分歧）、`file.php.`（尾端點分歧）、`cafe\u0301.txt`（Unicode 分歧）這種「在某一套規則下完全正常、在另一套規則下變成別的東西」的輸入。這正是 confusion 類漏洞的共同特徵，也是為什麼光靠「黑名單幾個壞字元」永遠補不完——你要補的是「兩層之間的規則差」，不是某幾個字元。

## 底層機制：正規化器到底在吵什麼

三件事決定了兩個正規化器會不會分歧：

```text
  ① 分隔符集合       POSIX: 只有 /          → \ 是普通字元
                     Windows: / 和 \ 都是    → \ 會切路徑

  ② .. 的語意        「往上一層」 vs 「字面字串」
                     大多數同意，但遇到根目錄邊界（爬過頭）行為不同

  ③ 根 / 磁碟機的概念  POSIX: 以 / 為唯一根
                     Windows: C:\、\\server\share（UNC）、\\?\（原樣）各自是根
```

連最基本的 `.` 與 `..` 折疊，三個正規化器也只在分隔符方向上一致、在別處分家：

```text
'/a/b/..'                    '/a/b/.'
   posixpath -> '/a'            posixpath -> '/a/b'
   ntpath    -> '\\a'           ntpath    -> '\\a\\b'
   naive     -> '/a'            naive     -> '/a/b'
```

`..` 往上折一層、`.` 原地不動，這三者語意一致——但 `ntpath` 一律吐 `\` 分隔符。光是「折完之後分隔符是 `/` 還是 `\`」這個差別，就足以讓一個「比對必須以 `/var/www/` 開頭」的字串檢查在 Windows 正規化器的輸出上整個失效。

`..` 爬到根以上時各家會「夾住」（clamp）在根，不會真的爬出去——`C:\a\..\..\..\windows` 被 `ntpath` 折成 `C:\windows`，多餘的 `..` 被吞掉。這個「夾住」行為本身也是分歧來源：有的實作夾、有的實作讓它變成相對路徑逃出去。

最陰險的一層是**符號連結**。`normpath` 是純字串運算，**它完全不碰檔案系統**；而真正開檔案時，核心會逐層解析 symlink。這兩者必然分歧。實測（WSL，建一個 `static/link -> ../../secret` 的符號連結）：

```text
輸入路徑       : /tmp/cc-p3-sym/app/static/link/key.txt
normpath       : /tmp/cc-p3-sym/app/static/link/key.txt
realpath       : /tmp/cc-p3-sym/secret/key.txt
normpath 在 base 內?: True
realpath 在 base 內?: False
```

這四行是整章的靈魂：**`normpath` 認為路徑還在 `app/static` 底下（檢查通過），`realpath` 解開 symlink 後才發現它其實在 `secret`（實際讀到不該讀的）。** 你的白名單檢查若用前者、開檔用後者，縫就在這。`realpath`（`ntpath` 在 Windows 上對應 `os.path.realpath`，底層是 `GetFinalPathNameByHandle`）會解析 symlink，`normpath` 不會——**偵測與修補的關鍵全在這個差別上**。

## 進一步：Windows 特有的歧義層

Windows 的路徑規則多到可以自成一門課。幾個對 confusion 最關鍵的，用 `ntpath` 實測：

```text
'C:\\temp\\file.txt.'      -> normpath='C:\\temp\\file.txt.'     # 尾端點：normpath 不刪
'C:\\temp\\file.txt   '    -> normpath='C:\\temp\\file.txt   '   # 尾端空白：normpath 不刪
'\\\\?\\C:\\temp\\..\\x'   -> normpath='\\\\?\\C:\\x'            # \\?\ 原樣前綴
'C:\\temp\\CON'            -> normpath='C:\\temp\\CON'           # 裝置名：normpath 無感
```

每一行都是一個「正規化層和檔案系統層不同步」的點：

- **尾端點與空白**：`ntpath.normpath` **保留** `file.txt.` 和 `file.txt   ` 的尾端點／空白，但 Win32 檔案系統層在真正開檔時會**悄悄把它們剝掉**，`file.txt.` 和 `file.txt` 開到同一個檔。於是一個「副檔名必須是 `.txt` 才放行、是 `.php` 才交給直譯器」的檢查，看到 `shell.php.`（結尾有點）以為副檔名是「空」或「`.`」而放行，檔案系統卻開成 `shell.php`。檢查層和開檔層對「這個檔名是什麼」分歧。
- **`\\?\` 原樣前綴**：這個前綴告訴 Win32「**別正規化我**，原樣傳給核心」。它會關掉 `..` 折疊、尾端點剝除等所有「貼心」處理。一個以為「我已經把 `..` 正規化掉了」的過濾器，遇到 `\\?\` 可能整個邏輯被繞過。
- **裝置名**（`CON`、`NUL`、`PRN`、`AUX`、`COM1`…）：這些名字在任何目錄下都會被 Win32 解讀成裝置而非檔案，`normpath` 對它們毫無反應。這在 DoS 與某些讀寫重定向上有歷史。
- **UNC（`\\server\share`）**：`\\` 開頭讓路徑變成網路路徑，`ntpath.splitdrive('\\\\server\\share\\x')` 會把 `\\server\share` 整段當成「磁碟機」。naive 版把 `\\` 折成單一 `/` 會完全丟失這個語意——一個把 `\\` 當「多重斜線」壓掉的過濾器，可能把本地路徑誤判成能連出去的 UNC，或反之。差分實測清楚呈現這個丟失：

```text
'\\\\server\\share\\x'
   posixpath.normpath   -> '\\\\server\\share\\x'   # POSIX 當普通字元，原樣
   ntpath.normpath      -> '\\\\server\\share\\x'   # Windows 認得是 UNC，保留雙斜線
   naive                -> '/server/share/x'        # 壓成單斜線，UNC 語意蒸發了
```

此外 `..` 爬到根以上時各實作的「夾住」行為也是分歧源。`ntpath` 把 `C:\a\..\..\..\windows` 折成 `C:\windows`——多出來的兩個 `..` 被吞掉、夾在磁碟機根，不會真的爬出去。但不是每個正規化器都這樣夾：有的會讓多餘的 `..` 變成相對路徑逃逸。你系統裡「檢查器怎麼夾」和「開檔器怎麼夾」若不同，`/base/../../../etc` 這類「故意爬過頭」的輸入就卡在中間。

> **影響等級（概念帶過）**：以上分歧跨到信任邊界時，典型後果是 **path traversal（讀到白名單外的檔案）** 與 **存取控制繞過（檔名偽裝騙過副檔名檢查）**。影響從資訊洩漏到——若下游會把檔案當程式碼執行——RCE 都有可能。本章不展開攻擊鏈；我們要的是「看出縫在哪、把它量出來、把它補掉」。

### 分歧有方向性：哪一邊檢查、哪一邊開檔

和 [Ch 3](./03-parser-differential-theory.md) 強調的一樣，分歧是對稱的（A≠B），可利用性卻有方向。要讓路徑分歧變成漏洞，得讓它朝「檢查那側看到安全值、開檔那側看到危險值」倒。以上面 symlink 的例子：若**檢查用 `normpath`（看到還在 base 內 → 放行）、開檔用會解 symlink 的系統呼叫（實際讀到 base 外）**，方向對了，就是 traversal；反過來（檢查解 symlink、開檔用字串）則檢查會先擋下，打不穿。所以拿到一個路徑分歧後，第一件事永遠是確認「我的系統裡誰在檢查、誰在開檔，它們各用哪套規則」——這一步差分器不會幫你做，要你對著自己的架構畫出來。

## 對比與取捨

| 正規化方式 | 碰檔案系統？ | 處理 symlink？ | 處理 `\` / UNC / 裝置名？ | 適用 |
|---|---|---|---|---|
| 手寫 naive（split/replace）| 否 | 否 | 幾乎都錯 | 永遠不要單獨用來做安全檢查 |
| `posixpath.normpath` | 否 | 否 | 把 `\` 當普通字元 | 確定輸入是純 POSIX 路徑時的字串折疊 |
| `ntpath.normpath` | 否 | 否 | 認得 `\`、磁碟機、UNC；不剝尾端點 | Windows 路徑的字串折疊 |
| `os.path.realpath` | **是** | **是** | 依平台 | 安全檢查的正確起點：解到真實目標再驗 |
| `pathlib.Path.resolve()` | 是（`strict` 可選）| 是 | 依平台 | 同上，物件式 API，建議搭 `is_relative_to()` |

重點：**前三個都是純字串運算，不能單獨拿來擋 traversal**，因為它們看不到 symlink，也可能和真正開檔的那層規則不同。安全檢查必須建立在「會真的解析到最終實體路徑」的 `realpath`/`resolve()` 之上。

另一個常被問的取捨：「那我乾脆完全不接受帶路徑分隔符的輸入、只收純檔名不就好了？」能這樣當然最好——**縮小輸入的合法集合永遠比事後清洗安全**。若你的欄位語意上只該是一個檔名（沒有子目錄），就用白名單字元集（例如只允許 `[A-Za-z0-9._-]` 且拒絕以 `.` 開頭）把 `/`、`\`、`..`、`%`、控制字元一律擋在門外，根本不給正規化器分家的機會。只有在業務上真的需要多層路徑時，才回到 `realpath` + `is_relative_to` 這條較重的路。

## 踩雷集錦

1. **以為「把 `..` 刪掉」就安全**：`....//` 刪掉中間 `..` 會變回 `../`；`..%2f` 解碼後才現形。正確做法是「把路徑當分隔序列折疊」，不是字串替換刪字。
2. **用 `normpath` 的結果做白名單檢查**：`normpath` 不解 symlink，`startswith(base)` 回 `True` 不代表檔案真的在 `base` 裡（見上面 realpath 實測）。要用 `realpath`／`resolve()`。
3. **跨平台把路徑在元件間傳來傳去**：Linux 檢查器用 POSIX 規則、下游 Windows 元件（或會吃 `\` 的函式庫）用 Windows 規則，`\` 的語意分歧就是縫。統一在入口正規化成單一形式。
4. **忘了尾端點／空白會被 Win32 剝掉**：`shell.php.`、`shell.php ` 在檢查層看起來副檔名「不是 php」，開檔層卻開成 `shell.php`。副檔名檢查要在「檔案系統會看到的最終名字」上做。
5. **把 UNC 的 `\\` 當多重斜線壓掉**：`\\server\share` 被壓成 `/server/share` 會丟失「這是網路路徑」的語意，可能誤放一個會連出去的路徑（SSRF 味道）。
6. **`strict=False` 的 `resolve()`**：路徑不存在時 `Path.resolve()`（Python 3.6+ 預設非 strict）仍會盡量折疊但不保證解到真實 symlink 目標。安全檢查要處理「檔案不存在」的情況，別讓它靜默通過。
7. **用 `startswith(base)` 而非 `is_relative_to(base)`**：`"/srv/app-evil".startswith("/srv/app")` 回 `True`，但 `/srv/app-evil` 根本不在 `/srv/app` 底下。前綴字串比對會把「名字開頭剛好一樣的兄弟目錄」誤判成在內。要比的是路徑分量關係，不是字元前綴。
8. **先解碼才正規化、還是先正規化才解碼**：`..%2f` 若先正規化（此時 `%2f` 還是三個字元、不是分隔符）再解碼，就漏掉了這一層的 `..`；順序反了歧義就現形。解碼與正規化的順序必須和下游一致，且只做一次。

## 進階：再往深一層

真正嚴謹的 traversal 防禦還要面對 **TOCTOU（time-of-check to time-of-use）**：你 `realpath` 檢查完到真正 `open` 之間，攻擊者可能把一個普通檔案換成 symlink。正解是「檢查和開檔用同一個 file descriptor」——Linux 的 `openat(O_NOFOLLOW)` 逐層開、或 `open` 之後對 fd 做 `fstat` 驗證 inode，而不是對路徑字串重跑一次檢查。這把「路徑這個字串」換成「核心握著的這個 handle」，讓檢查和使用指向同一個不可被中途調包的對象。

另一個深水區是 **Unicode 正規化與大小寫**：Windows 和 macOS 的檔案系統預設大小寫不敏感，`Secret.txt` 和 `secret.txt` 是同一個檔，但你的白名單字串比對可能大小寫敏感；再加上 Unicode 的 NFC/NFD——同一個「é」有兩種完全不同的位元組表示。**真實輸出**：

```text
NFC bytes: b'caf\xc3\xa9.txt'      # é = U+00E9 單一碼位
NFD bytes: b'cafe\xcc\x81.txt'     # e + U+0301 組合重音，位元組完全不同
字串相等? False
normalize 後相等? True
```

這兩個字串在你的白名單裡是兩個不同的 key（`==` 回 `False`），但 macOS 的 HFS+／APFS 會把它們正規化成同一個檔名——於是「不在白名單的 `cafe\u0301.txt`」開到了「白名單裡的 `caf\u00e9.txt`」那個檔。再疊上 best-fit（[Part 1](./05-windows-ansi-unicode-acp.md)），「同一個檔名」的表示法可以有一大堆。偵測這類分歧要先把兩邊都 `unicodedata.normalize("NFC", ...)` 到同一個 form、統一大小寫規則，再比對——否則你的白名單比的是「位元組」，檔案系統比的是「正規化後的名字」，兩者分家。

對應到程式碼，TOCTOU-safe 的開檔長這樣（概念示意，Linux）：

```python
# 進階：用 fd 錨定，避免「檢查路徑字串、開檔卻被中途調包」
import os
def open_within(base_fd, name):
    # O_NOFOLLOW：這一層若是 symlink 就拒絕，不跟著跳
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=base_fd)
    st = os.fstat(fd)                 # 對「已開啟的這個 fd」驗，而非對路徑字串重查
    # 可在此驗 st.st_dev / st.st_ino 是否仍是預期的那個實體
    return fd
```

它把安全性錨定在「核心握著的這個 handle」上，而不是「路徑這個會被重新解析的字串」上——這是 path 這類字串層分歧在系統程式設計裡的終極修補方向。

把這套 fd 錨定的思路抽象一層，你會發現它其實就是 [Ch 39](./39-defense-strict-parsing.md) 要講的「單一真相來源」原則的一個特例：讓「檢查的對象」和「使用的對象」是**物理上同一個東西**，而不是「兩次解析同一個字串、祈禱結果一樣」。整門課所有的修補，骨子裡都是這同一句話的不同形狀。

## 收在偵測與修補

路徑分歧的防禦有一條鐵律：**正規化（canonicalize）要做，但不能用它的結果直接比字串——要用它解出來的「實體位置」做唯一一次權威驗證。** 把這條律拆成可落地的偵測與修補。

### 偵測一：正規化後再比對白名單（不是比對原字串）

錯誤寫法是對使用者原字串做 `startswith`，或對 `normpath` 的結果做 `startswith`（上面實測過它會放行 symlink 逃逸）。正確的偵測／驗證是「解到實體路徑、再用 `is_relative_to` 判關係」：

```python
# safe_resolve.py — 正確的「canonicalize 後驗證」
from pathlib import Path

def resolve_within(base: str, user_path: str) -> Path:
    base = Path(base).resolve(strict=True)          # 解到實體、要求 base 真的存在
    target = (base / user_path).resolve(strict=False)
    # 關鍵：用解完 symlink 的實體路徑判「是否真的在 base 底下」
    if not target.is_relative_to(base):             # Python 3.9+
        raise PermissionError(f"path escapes base: {user_path!r} -> {target}")
    return target

# 示意：這些都會被擋下來
for p in ["../../etc/passwd", "static/link/key.txt", "..\\..\\secret", "foo/../../bar"]:
    try:
        print(p, "=>", resolve_within("/srv/app/public", p))
    except PermissionError as e:
        print(p, "=> 擋下:", e)
```

重點有三：`resolve()` 會解 symlink（擋掉上面 `link -> ../../secret` 那種 `normpath` 擋不住的逃逸）；`is_relative_to` 比 `str.startswith` 嚴謹（`startswith("/srv/app")` 會把 `/srv/app-evil` 誤判成在內，`is_relative_to` 不會）；`strict=True` 的 base 確保你比對的錨點真的存在、沒被換成 symlink。

### 偵測二：把「兩種正規化視角的分歧」做成 CI 檢查

把本章的差分器放進 CI，餵一組「已知會分家」的向量，監看你系統**實際用到的那幾個正規化器**是否對同一輸入給出不同答案。更直接的高危訊號是「字串層視角」和「實體層視角」對『是否在 base 內』答案不同：

```python
# ci_path_differ.py — 字串視角 vs 實體視角的分歧偵測
import os.path

def lexical_vs_real(base, path):
    base_r = os.path.realpath(base)
    lexical = os.path.normpath(os.path.join(base, path))   # 只折字串
    real    = os.path.realpath(os.path.join(base, path))   # 解 symlink 到實體
    inside_lexical = lexical.startswith(base_r)
    inside_real    = real.startswith(base_r)
    return inside_lexical, inside_real, (inside_lexical != inside_real)

# (True, False, True) = 字串檢查放行、實體其實在外面 = 必須告警
```

在 WSL 建一個 `static/evil -> ../../../secret` 的 symlink 跑這個偵測，**真實輸出**：

```text
static/ok.txt          -> lexical_inside=True real_inside=True 分歧=False
static/evil/key        -> lexical_inside=True real_inside=False 分歧=True
../../secret/key       -> lexical_inside=False real_inside=False 分歧=False
a/../b                 -> lexical_inside=True real_inside=True 分歧=False
```

看這四行就懂這個偵測的威力：`../../secret/key` 這種「明目張膽的 traversal」兩個視角**都**說在外面（`分歧=False`），反而不是重點——它本來就會被任何檢查擋下。真正要抓的是 `static/evil/key`：字串視角（lexical）說它乖乖在 `public` 底下、`分歧=True` 才暴露出「實體其實指到 `secret`」。**`分歧=True` 的那一條就是你要寫進告警規則的樣態：凡是「字串檢查說安全、實體位置說危險」的輸入，一律當攻擊嘗試記錄並拒絕。** 這不需要你事先知道攻擊者會用哪個具體 payload，它直接量「分歧本身」——這正是整門課「分歧即訊號」在防禦側的具體落地。

### 修補：在入口做唯一一次權威正規化，並拒絕可疑樣態

1. **單一真相來源**：在請求入口把路徑正規化成**一種**規範形式（決定好分隔符、解碼、Unicode form、大小寫規則），之後整條鏈都只用這個形式，不要讓下游各自再正規化一次——每多一次轉換就多一條縫。
2. **用 `realpath`／`resolve()` + `is_relative_to` 做邊界驗證**，不要用 `normpath` + `startswith`。
3. **主動拒絕可疑樣態**而非試圖「清洗」：含 `..` 片段、含 `\`（在只該有 POSIX 路徑的地方）、含 `%2f`／`%5c`／雙重編碼、UNC 前綴 `\\`、`\\?\` 前綴、裝置名、尾端點或空白——這些在一個「只該收相對檔名」的欄位裡出現，就直接拒絕，不要嘗試修正（修正會製造 `....//` 那種二次歧義）。
4. **TOCTOU**：檢查與開檔要指向同一個實體——Linux 用 `openat(..., O_NOFOLLOW)` 逐層開或對 fd `fstat` 驗 inode，別對路徑字串重跑檢查（見下節）。

## 動手練習

1. 把本章 `ch17_path.py` 的 `tests` 換成你自己系統會收到的路徑格式（例如你的上傳目錄、你的 API 路由參數），跑一遍差分，看 posixpath / ntpath / naive 在哪些輸入上分家。
2. 自己建一個 `static/link -> ../secret` 的 symlink，寫一個「只用 `normpath` + `startswith`」的假檢查，證明你能讓它回報「安全」而實際 `realpath` 在 base 外。再把檢查換成 `realpath`，看它擋下來。
3. 在 Windows 上建一個名為 `test.txt.`（結尾一個點）的檔案（用 `\\?\` 前綴才建得出來），再用一般路徑 `test.txt` 去開它，親眼看到尾端點被剝掉、兩個名字開到同一個檔。
4. 把本章兩個偵測器（`resolve_within` 與 `lexical_vs_real`）合成一個小 library，對你手邊任一個會吃「使用者給的檔名」的專案跑一遍它的路由／上傳參數，看有沒有輸入觸發 `分歧=True`；有的話，那就是一條該補的縫。

## 本章重點整理

- 「路徑」是一族互不相容的格式（POSIX／Windows／UNC／`\\?\`），不同正規化器對同一字串必然在某些輸入上分歧。
- `normpath` 是純字串折疊、不解 symlink；安全檢查必須建立在會解到實體路徑的 `realpath`／`resolve()` 上，否則 `startswith(base)` 的通過沒有意義。
- Windows 特有坑：尾端點／空白被檔案系統剝除、`\\?\` 關掉正規化、裝置名、UNC——都讓「檢查層看到的名字」和「開檔層看到的名字」分家。
- 偵測的核心訊號是「字串視角 vs 實體視角對『是否在 base 內』答案不同」，修補的核心是「入口唯一一次權威正規化 + `realpath`/`resolve()` + `is_relative_to`，可疑樣態直接拒絕」。

## 自我檢核

- [ ] 能解釋為什麼 `posixpath` 和 `ntpath` 對 `/app/static/..\..\secret` 給出不同結果，而兩者在各自平台上都對
- [ ] 知道 `normpath` 和 `realpath` 的根本差別，以及為什麼安全檢查只能用後者
- [ ] 能說出至少兩個 Windows 特有的路徑歧義（尾端點、`\\?\`、裝置名、UNC 擇二）
- [ ] 知道做完 `realpath` 檢查還可能被 TOCTOU 打穿，以及 `openat`/fd 驗證為什麼能擋
- [ ] 能寫出「字串視角 vs 實體視角分歧」的偵測，並解釋為什麼它比黑名單幾個壞字元更可靠
- [ ] 知道為什麼安全檢查要用 `is_relative_to` 而不是 `str.startswith`

## 延伸閱讀

### 官方文件 / Spec

- **[Naming Files, Paths, and Namespaces（Microsoft Learn）](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)**
  - **讀哪裡**：「Naming Conventions」與「Win32 File Namespaces」兩節，特別是 `\\?\` 前綴、尾端點／空白剝除、保留裝置名清單
  - **和本章的關聯**：本章 `ntpath` 實測到的每一個 Windows 歧義，根因都在這份文件；它說明了為什麼檔案系統層和 `normpath` 會不同步
- **[Python `os.path` 文件](https://docs.python.org/3/library/os.path.html)** 與 **[`pathlib`](https://docs.python.org/3/library/pathlib.html)**
  - **讀哪裡**：`normpath`、`realpath` 的差別說明；`pathlib` 的 `resolve()` 與 `is_relative_to()`
  - **注意**：`realpath` 的 `strict` 參數（3.10+）決定路徑不存在時是否拋錯，安全檢查要想清楚要哪種

### 部落格 / 研究

- **[OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)**
  - **這篇說什麼**：traversal 的成因與各種編碼變體（`..%2f`、`..%5c`、雙重編碼）的清單
  - **讀哪裡**：變體清單那段，拿來當你差分測試的輸入向量來源
  - **為什麼值得讀**：它把「同一個往上爬的意圖」的各種表示法列全了，正是你要餵進 differ 的語料

- **[Snyk — Zip Slip Vulnerability](https://security.snyk.io/research/zip-slip-vulnerability)**
  - **這篇說什麼**：解壓縮時 entry 名稱含 `../` 寫出到目標目錄之外——本章路徑分歧在「解壓」這個情境的具體化，影響橫跨大量語言的壓縮函式庫
  - **讀哪裡**：根因與修補那段（「驗證解出來的目標路徑是否仍在目的目錄內」正是本章的 `is_relative_to` 修補）

- **[RFC 3986 — URI Generic Syntax，Section 5.2「Relative Resolution」與 5.2.4「Remove Dot Segments」](https://www.rfc-editor.org/rfc/rfc3986#section-5.2.4)**
  - **讀哪裡**：5.2.4 的「remove_dot_segments」演算法——它是 `..`/`.` 折疊的權威定義，很多實作沒完全照它做而產生分歧
  - **和本章的關聯**：下一章（Ch 18）的 URL path 正規化就是這段演算法；先看它能幫你理解「正式規格怎麼折」和手寫 naive 版差在哪

### 書籍

- **《The Tangled Web》— Michał Zalewski（No Starch Press, 2011）**
  - **這本書的定位**：雖然年代較早，但對「同一個資源在不同層有不同名字」這類歧義的根因講得極透，和本課骨架完全一致
  - **讀哪幾章**：第 2 章（URL）與談檔案路徑、同源判定的章節與本章最相關

### 相關課程

- **[`web_exploitation` — SSRF / 路徑相關章節](../web_exploitation/README.md)**：那門課從攻擊視角用這些路徑技巧；本章補上「為什麼兩個正規化器會分歧」的 parser 視角，兩邊對照著讀最清楚。
- **[`code_auditing`](../code_auditing/README.md)**：審計時怎麼在資料流上標出「正規化在哪一層、白名單檢查在哪一層、兩者之間有沒有別的轉換」——那正是本章的縫會出現的地方。

搞定了「路徑」這個字串家族的分歧，下一章我們把同一套差分方法對準更混亂的 **URL**——WHATWG 和 RFC 3986 兩份規格對同一個 URL 的 host 能給出完全不同的答案，而 host 正是 SSRF 與開放重導的信任邊界。

→ [Ch 18 URL 解析差異：WHATWG vs RFC 3986](./18-url-parsing-differentials.md)
