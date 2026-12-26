# Ch 38 — 把 confusion 納入 code audit

> **目標**：學會在 code review 和 SAST 裡「一眼認出」會生出 confusion 的三種程式樣態——先驗證後轉換、多個 parser 讀同一份輸入、normalize 順序錯——並用 grep／Semgrep pattern 把它們變成能實跑、能放進 CI 的規則，最後收斂成一份審計 checklist。連結 [code_auditing](../code_auditing/README.md)。

> **環境**：WSL / Windows 皆可。本章的 grep pattern 在一個自架的最小範例 app 上**實跑**並貼真實輸出；Semgrep 規則因本機未裝 Semgrep，標為「示意、未實測」並說明怎麼自己驗。

## 為什麼需要這個？

[Ch 36](./36-systematic-differential-testing.md)、[Ch 37](./37-fuzzing-parser-differentials.md) 都是**執行期**偵測——要先把程式跑起來、餵輸入、比輸出。但很多時候你拿到的是一份原始碼，還沒有可跑的環境；或者你是 reviewer，要在 PR 階段就把風險攔下來。這時你需要**靜態**地、只讀碼就認出 confusion 的能力。

這件事為什麼不能交給現成 SAST？因為主流 SAST 的 taint 分析盯的是「污染資料流到危險 sink」（source → sink），而 confusion 的洞往往**沒有傳統意義的 sink**：`urlsplit(url).hostname` 和 `requests.get(url)` 兩行都「正常」，SAST 看每一行都乾淨——問題在「這兩行用了兩套 URL 解析」這個**跨行、跨元件的關係**，不在任何單一 sink（[Ch 1](./01-confusion-overview.md) 對比表、[Ch 4](./04-attacker-mental-model.md) 踩雷 1）。所以 confusion 的 code audit 不是找 sink，是**找樣態（pattern）**——找那種「結構上註定會分歧」的寫法。

這一章教你把 [Ch 4](./04-attacker-mental-model.md) 的錯位圖樣，翻譯成「在原始碼裡長什麼樣、用什麼 pattern 撈得到」。

## 先建立直覺

把 confusion 的 code audit 想成「找結構，不找髒字」。傳統注入審計找的是「髒資料有沒有進危險函式」——是一種「髒字追蹤」。confusion 審計找的是「程式的**形狀**對不對」：

```text
   傳統注入審計（找髒字流向）        confusion 審計（找形狀）
   ──────────────────────          ──────────────────
   user_input ──▶ … ──▶ exec()      驗證 ──▶ 轉換 ──▶ 使用   （順序錯？）
                       ↑ sink                   ─┬▶ parserA ─▶ 驗證
   盯「髒字有沒有到 sink」             輸入 ─┤                      （兩條路各讀一次？）
                                           └▶ parserB ─▶ 使用
```

右邊沒有「髒字」也沒有「sink」——輸入可能完全合法、每個函式都是正經 API。你盯的是**三種形狀**：驗證和轉換的先後、同一輸入被幾個 parser 讀、normalize 擺在驗證的哪一側。認得這三種形狀，code audit 就從「逐行讀懂語意」變成「掃描特定結構」。

> 如果你對「轉換點／信任決策點／兩種錯位圖樣」還不熟，先回看 [Ch 4](./04-attacker-mental-model.md)——本章就是把那張資料流圖上的錯位，對應到原始碼裡可 grep 的文字樣態。

## 核心概念：三種會生出 confusion 的程式樣態

把 [Ch 4](./04-attacker-mental-model.md) 的錯位圖樣收斂成三種「一看到就該停下來追」的 code 樣態。我做了一個最小範例 app（兩檔，刻意各埋一種），邊看邊對。

**樣態 1：多個 parser 讀同一份輸入（空間錯位，[Ch 4](./04-attacker-mental-model.md) 圖樣 B）。** 同一個 `url`，驗證用一個解析器、執行用另一個：

```python
# sample_app/avatar.py
ALLOW = {"cdn.example.com", "img.example.com"}

def fetch_avatar(url):
    host = urlsplit(url).hostname            # 驗證用 urllib
    if host not in ALLOW:
        raise ValueError("host not allowed")
    return requests.get(url, timeout=3).content   # 執行用 requests（另一套 URL 解析）
```

`urlsplit(url)` 驗證、`requests.get(url)` 執行——兩次解析同一個 `url` 字串，但用的是兩套實作。這是最典型的 SSRF confusion 溫床。**audit 訊號：同一個變數被餵進兩個不同的「會解析它」的函式。**

**樣態 2：先驗證後轉換 / sanitize 輸出被再解析（時間錯位，圖樣 A）。** 驗證看到的值，之後又被改寫：

```javascript
// sample_app/upload.js
function render(userHtml) {
  const clean = DOMPurify.sanitize(userHtml);
  document.getElementById('out').innerHTML = clean;   // 瀏覽器第二個 parser
}
function check(p) {
  if (!/^\/safe\//.test(p)) return false;
  return decodeURIComponent(p);                       // 驗證後才 decode
}
```

兩個都是「驗證/淨化的結果，之後又經過一次轉換」：`sanitize` 的輸出被 `innerHTML` 再解析一次（mXSS，[Ch 28](./28-mutation-xss.md)）；`check` 先用正則驗證、**驗證過了才 `decodeURIComponent`**——驗證看到的是編碼前的字串，使用的是 decode 後的。**audit 訊號：驗證（regex/比對）和 decode/normalize 的先後顛倒。**

**樣態 3：normalize 順序錯（驗證夾在 normalize 的錯誤一側）。**

```python
# sample_app/avatar.py
def normalize_then_check(path):
    if ".." in path:
        raise ValueError("traversal")
    import os
    return os.path.normpath(path)            # normpath 之後才可能摺出 ..，但檢查已過
```

先檢查 `..`、**後**才 `normpath`——但 `normpath` 處理 `foo/bar/../../..` 或反斜線後才可能摺出 `..`，而檢查早就過了（[Ch 17](./17-path-normalization.md)）。**audit 訊號：validation 和 normalize 同時出現，且 validation 在前。**

## 底層機制：把樣態變成可實跑的 grep pattern

樣態認得出來，下一步是把它變成機器能撈的 pattern。最便宜的是 grep——它撈不出「關係」，但能撈出「關係的端點」，把人的注意力導到該讀的幾行。對上面的範例 app 實跑三組 grep，真實輸出：

```text
=== grep 樣態 1：同一輸入被兩個 URL 解析器各讀一次 ===
sample_app/avatar.py:2:from urllib.parse import urlsplit
sample_app/avatar.py:8:    host = urlsplit(url).hostname            # 驗證用 urllib

=== grep 樣態 2：sanitize 輸出流向 innerHTML/dangerouslySetInnerHTML ===
sample_app/upload.js:3:  // 反樣態 2：先驗證後轉換——sanitize 的字串又被 innerHTML 重新解析
sample_app/upload.js:4:  const clean = DOMPurify.sanitize(userHtml);
sample_app/upload.js:5:  document.getElementById('out').innerHTML = clean;   // 瀏覽器第二個 parser

=== grep 樣態 3：normalize/decode 與驗證的先後 ===
sample_app/avatar.py:18:    return os.path.normpath(path)            # normpath 之後才可能摺出 ..，但檢查已過
sample_app/upload.js:10:  return decodeURIComponent(p);                       // 驗證後才 decode
```

產生這三組輸出的 grep：

```bash
# 樣態 1：解析器出現點（人工接著看「同一個變數是否也流向另一個解析/連線函式」）
grep -rnE "urlsplit|urlparse|new URL|parse_url" sample_app/
# 樣態 2：sanitize 輸出流向再解析點
grep -rnE "innerHTML|dangerouslySetInnerHTML|sanitize" sample_app/
# 樣態 3：normalize/decode（接著看上下三行有沒有驗證）
grep -rnE "normpath|realpath|decodeURIComponent|unquote|NFKC|casefold" sample_app/
```

grep 的定位要擺正：**它不判斷有沒有洞，它把「值得人讀的幾行」從幾萬行裡撈出來。** 樣態 1 的 grep 只撈到 `urlsplit` 出現的那行——接下來是**人**去看「這個 `url` 變數是不是也流進了 `requests.get`／`httpx`／`fetch`」。grep 負責把注意力聚焦，判斷仍是人的工作。這就是 grep 在 confusion 審計裡的正確用法：**撈端點、縮範圍**，不奢望它撈關係。

### 走一遍：從一行 grep 命中到確認可疑

把「grep 撈端點、人判關係」這套實際走一遍，看 reviewer 腦中的動作。grep 命中 `avatar.py:8: host = urlsplit(url).hostname`，接著逐問：

```text
   問 1：這個 url 變數從哪來？          → 函式參數，外部可控（使用者貼的頭像網址）
   問 2：host 之後被拿去做什麼？        → if host not in ALLOW：信任決策（白名單）✓ 有信任邊界
   問 3：同一個 url 變數還流向哪？       → requests.get(url)：第二次解析，用的是另一套實作
   問 4：兩套實作遵同一份規格嗎？        → urllib 遵 RFC、requests 底層另有處理 → 不保證一致
   → 結論：空間錯位（圖樣B）候選，升級到「用差分工具證」
```

四個問題走完，你就把一行 grep 命中，變成一個「有信任邊界、有第二解析、規格可能不同」的明確可疑點——而且也知道了下一步要證什麼（這兩套 URL 解析對含 `\`/`@` 的輸入分不分歧）。這套「問 4 題」的流程可重複、不靠靈感，正是 [Ch 4](./04-attacker-mental-model.md) 第 2 步「找錯位」在讀碼時的具體動作。反過來，如果問 2 答「host 只拿去記 log、沒有信任決策」，你就當場把它刷掉（[Ch 4](./04-attacker-mental-model.md) 的刷無害轉換點）——grep 命中不等於可疑，問完 4 題才算。

## 進一步：用 Semgrep 撈「關係」

grep 撈不出「同一個變數流向兩個解析函式」這種關係，因為它不懂語法結構。Semgrep 懂——它在 AST 上比對，能用 metavariable（`$X`）綁定「同一個變數」。下面的規則**示意**怎麼撈樣態 1 與樣態 3（**本機未裝 Semgrep，以下規則未實測，標為理論預期**；驗證方式見後）：

```yaml
# confusion.yml — 示意規則（未實測）
rules:
  - id: url-parsed-by-two-impls
    languages: [python]
    message: >
      同一個 URL 變數被 urllib 驗證、又被 requests 連線——兩套 URL 解析，
      可能 parser differential（SSRF）。請確認驗證與連線用同一份解析結果。
    severity: WARNING
    patterns:
      - pattern: |
          $HOST = urlsplit($URL).hostname
          ...
          requests.get($URL, ...)
      # 關鍵：兩處用的是同一個 metavariable $URL → Semgrep 綁定「同一個變數」

  - id: validate-before-normalize
    languages: [python]
    message: >
      先檢查 '..' 再 normpath——normalize 可能在檢查後才摺出穿越序列。
      應先 normalize 再驗證，且驗證與使用同一份正規化結果。
    severity: ERROR
    patterns:
      - pattern: |
          if "..": in $P ...
          ...
          os.path.normpath($P)
```

Semgrep 比 grep 強的地方全在那個 `$URL`／`$P`——它要求**兩處是同一個變數**，於是「`urlsplit(a)` 和 `requests.get(b)`」這種不同變數的無害情況不會被誤報。這正是 grep 做不到、卻是 confusion 審計最需要的「關係」。

**怎麼自己驗這些規則**（本機沒裝 Semgrep 時）：`pip install semgrep`（或 `docker run returntocorp/semgrep`），把上面存成 `confusion.yml`，對範例 app 跑 `semgrep --config confusion.yml sample_app/`。預期它命中 `avatar.py` 的兩處。真實專案裡，Semgrep 的 pattern 要照你的 stack 調（`httpx`、`aiohttp`、`fetch`、`axios`…各是一條），這也是為什麼規則要版本化、進 repo 維護。

> 橫向對照：[code_auditing](../code_auditing/README.md) 系統教 SAST 與 taint 分析的工程——怎麼寫 source/sink/sanitizer 定義、怎麼降假陽性。本章只借它的工具（grep/Semgrep）來撈 confusion 專屬的「關係樣態」；想把 SAST 規則寫深、把 taint 追到跨函式，回那門課。confusion 審計是它的一個特化：sink 不明確，改撈「兩個 parser 讀同一輸入」的結構。

## 進一步：不裝 Semgrep 也能撈「關係」——用標準庫 ast 寫一個

上一節的 Semgrep 規則本機沒跑過，只能標理論預期。但「綁同一個變數」這件事不必等 Semgrep——Python 標準庫的 `ast` 就能做，而且可以當場跑。原理和 Semgrep 的 metavariable 一樣：在語法樹上找「同一個變數名，既被 `urlsplit()` 解析、又被 `requests.get()` 連線」，用變數名當綁定鍵。

```python
# dualparser.py（節錄核心）——grep 撈不到的「同一變數」關係，用 ast 綁起來
PARSE_FUNCS = {"urlsplit", "urlparse"}        # 驗證端解析器
SINK_FUNCS  = {"get", "post", "request"}      # 執行端連線（requests/httpx…）

def _arg_name(node):                          # 第一個位置參數若是純變數就回傳變數名
    if not node.args: return None
    first = node.args[0]
    return first.id if isinstance(first, ast.Name) else None

class DualParseVisitor(ast.NodeVisitor):
    def visit_Call(self, node):
        f = node.func
        if isinstance(f, ast.Name) and f.id in PARSE_FUNCS:        # urlsplit(x)
            v = _arg_name(node)
            if v: self.parsed.setdefault(v, node.lineno)
        if isinstance(f, ast.Attribute) and f.attr in SINK_FUNCS:  # requests.get(x)
            v = _arg_name(node)
            if v: self.sinks.setdefault(v, node.lineno)
        self.generic_visit(node)
# 對每個 FunctionDef 分別掃，報 set(parsed) & set(sinks)：同一變數既解析又連線
```

範例檔刻意埋了兩個函式：`fetch_avatar`（解析和連線都用 `url`，真分歧）與 `fetch_other`（解析 `a`、連線 `b`，不同變數、無害）。跑 `python3 -I dualparser.py sample_app/avatar.py` 的真實輸出：

```text
[樣態1] sample_app/avatar.py::fetch_avatar  變數 'url' 於 L9 被解析、於 L12 被連線 → 同一變數兩套解析
（掃描結束：只報『同一函式內同一變數既解析又連線』，不同變數的無害情況略過）
```

關鍵在它**只報 `fetch_avatar`、略過 `fetch_other`**——`fetch_other` 解析的是 `a`、連線的是 `b`，兩個不同變數，`set(parsed) & set(sinks)` 是空集。這正是 grep 做不到、Semgrep 要靠 metavariable 才做得到的「關係」：同一個 `grep -nE "urlsplit"` 會把 `fetch_avatar` 和 `fetch_other` 一起撈出來要人去分，ast 版直接幫你刷掉無害的那個。

要搬到你的技術棧，改那兩個集合即可：`SINK_FUNCS` 補上你真正用的 client 方法（`httpx`/`aiohttp` 的 `get`/`request`、`urlopen`…），`PARSE_FUNCS` 補上你的驗證端解析函式。`_arg_name` 只認「純變數當第一個位置參數」——這是刻意的保守：它寧可漏報 `requests.get(normalize(url))`（參數是運算式）也不亂報，因為 audit 工具的假陽性一高就會被關掉（[Ch 36](./36-systematic-differential-testing.md) 的可運營性）。要涵蓋「參數是運算式」「變數跨賦值」這些，就是該升級到真 data-flow 工具的訊號，不是硬把這支腳本改複雜。

這支腳本只實作了樣態 1；樣態 3（normalize 順序）是一個姊妹 visitor——在同一棵 `FunctionDef` 樹裡記錄「`..` 檢查的 `lineno`」和「`normpath` 呼叫的 `lineno`」，若檢查行號小於 normalize 行號就報「驗證在正規化之前」。同一個「在語法樹上比位置關係」的手法，換個節點類型就涵蓋另一條樣態，這也是 ast 比 grep 強的地方：grep 比不了「誰在前誰在後」，ast 的 `lineno` 天生就有。

這支（連樣態 3 也補上後約百行）的 `ast` 腳本當然不能取代 Semgrep——它只懂「同函式、純變數參數」這一個最窄的樣態，遇到跨函式傳遞、變數被重新賦值、參數是運算式就漏（想補這些就得走 [code_auditing](../code_auditing/README.md) 的 data-flow 工程）。但它示範了兩件事：**(1)**「綁同一個變數」不是魔法，標準庫就做得到；**(2)** 在沒有 Semgrep 的環境（受限主機、CI 不准裝第三方工具），你仍能用純標準庫寫一個「比 grep 準、涵蓋你最在意的那幾條樣態」的最小 linter。真實專案裡這類自製 ast 規則和 Semgrep 可以並存：Semgrep 跑通用規則，ast 腳本補那幾條你 stack 專屬、又想零依賴進 CI 的。

> 對照上一節 grep 撈 `unquote` 的結果——`grep -rnE "unquote" sample_app/avatar.py` 只命中 `from urllib.parse import ... unquote` 這行 import，連真正的使用點都不在裡面。這把「grep 撈端點、而且常常連端點都撈歪（撈到 import）」講得很白：grep 的命中要人再過一手，ast/Semgrep 則直接對準語法結構。

## 進一步：把差分工具接進 audit

靜態 pattern 撈到候選後，別停在「這裡可疑」。把 [Ch 36](./36-systematic-differential-testing.md) 的差分框架接上來，**當場驗證這兩個 parser 到底分不分歧**：grep 告訴你 `avatar.py` 同時用了 `urlsplit` 和 `requests`，你就把這兩個解析行為抽成兩個函式，餵進 `differential()`，看它對 `http://169.254.169.254\@cdn.example.com/` 之類的輸入是否分裂。靜態 audit 找「哪裡該查」，差分工具證「查了真的有分歧」——兩者串起來，審計報告才有從「可疑」到「實證」的那一步（這正是 [練習 F](./practice-f-confusion-audit-report.md) 要你走的流程）。

這條「靜態撈候選 → 差分證分歧」的管線，也是 confusion 審計和傳統 SAST 最不同的地方：傳統 SAST 的 finding 止於「資料流可達」，confusion 審計的 finding 可以附上「這組 parser 對這個輸入的真實分歧輸出」——證據等級完全不同。

## confusion 審計 checklist（可逐項打勾、可放 CI）

把全章收斂成一份能直接拿去 review 或接進 pipeline 的清單：

```text
┌─ 靜態掃描（grep 撈端點）──────────────────────────────┐
│ □ 撈出所有 URL 解析點（urlsplit/urlparse/new URL/…）   │
│ □ 撈出所有路徑正規化點（normpath/realpath/join）       │
│ □ 撈出所有 decode/normalize（unquote/decodeURIComponent│
│   /NFKC/casefold/base64）                              │
│ □ 撈出所有 sanitize 與其輸出的去向（innerHTML/模板）    │
├─ 關係判定（Semgrep 綁變數 / 人問 4 題）────────────────┤
│ □ 同一個變數是否流向兩個不同的解析/連線函式？（樣態1）  │
│ □ 驗證（regex/比對）是否在 decode/normalize 之前？（樣態2│
│   3）                                                  │
│ □ 每個解析點下游是否有信任決策？沒有就刷掉              │
│ □ 同一原始字串被重新解析幾次？>1 標為結構風險           │
├─ 實證（差分工具）────────────────────────────────────┤
│ □ 把兩個解析行為抽成函式，餵 differential()            │
│ □ 用含 \ @ # .. %2f 的輸入證分歧                        │
│ □ 確認分歧方向可利用（驗證安全值、執行危險值）          │
├─ 沉澱（進 CI）───────────────────────────────────────┤
│ □ Semgrep 規則收進 repo，PR 階段跑，配 baseline        │
│ □ 差分規則收進 CI，監控關鍵 parser 對是否分歧          │
└────────────────────────────────────────────────────────┘
```

這份清單的三段結構（靜態撈 → 關係判 → 差分證 → 沉澱）就是本章的骨架；把它貼在 PR 範本或 review 工具裡，confusion 審計就從「靠某個人記得要看」變成「流程保證會看」。

## 對比與取捨

| 審計手段 | 撈得到什麼 | 撈不到什麼 | 假陽性 |
|---|---|---|---|
| grep / ripgrep | 樣態的「端點」（解析函式、normalize 出現點） | 「關係」（是否同一變數、先後順序） | 高，靠人過濾 |
| 自製 `ast` 腳本 | 同函式內「同一變數」的關係（本章實跑） | 跨函式、重新賦值、運算式參數 | 低（窄而準、零依賴） |
| Semgrep（AST） | 「關係」（同一 metavariable、語句順序） | 跨函式、跨檔案的資料流 | 中 |
| SAST + taint（[code_auditing](../code_auditing/README.md)） | 跨函式污染流 | confusion 的「無 sink」洞仍常漏 | 中低但要調 |
| 人工 review | 全部（含架構層錯位） | 規模（人讀不完幾萬行） | 低但慢 |
| 差分測試（[Ch 36](./36-systematic-differential-testing.md)） | 「真的分不分歧」的實證 | 哪裡該查（要靠前四項定位） | 最低（有實證） |

讀表重點：**沒有單一手段能獨力搞定 confusion 審計。** 正確的流水線是「grep 撈端點 → Semgrep 收關係 → 人判架構 → 差分證分歧」，每一層把範圍縮小、證據加強。把希望全押在 SAST 上，會系統性漏掉本課全部的洞類型（它們多半無明確 sink）。

## 踩雷集錦

1. **錯誤直覺：「跑個 SAST 掃一遍就算審計過 confusion 了。」** 正確認識：主流 SAST 盯 source→sink，而 confusion 多半無明確 sink（兩行都正常，問題在它們的關係）。SAST 綠燈不代表沒有 confusion——它根本沒在找這個。

2. **錯誤直覺：「grep 撈到就是洞。」** 正確認識：grep 只撈樣態的端點，撈不到關係。撈到 `urlsplit` 不代表有洞，要人接著確認「同一個變數是否也流向另一個解析/連線函式」。grep 的價值是縮範圍，不是下判斷。

3. **錯誤直覺：「Semgrep 規則寫一條通用的就夠。」** 正確認識：confusion 的 parser 是 stack-specific 的——`requests`/`httpx`/`aiohttp`/`fetch`/`axios` 各要一條，URL/路徑/XML/JSON 各一套。規則要照你的技術棧列舉、進 repo 版本化，否則漏撈。

4. **錯誤直覺：「找到一個 normalize 就報一個洞。」** 正確認識：normalize 遍地都是，絕大多數無害（[Ch 4](./04-attacker-mental-model.md) 進階）。樣態 3 的危險**前提是「驗證在 normalize 之前」**——只撈到 normalize、沒確認它和驗證的先後，就是假陽性。pattern 要撈的是「順序」，不是「有沒有 normalize」。

5. **錯誤直覺：「審計報告寫『這裡可疑』就夠了。」** 正確認識：confusion 審計能做到「附上這組 parser 對某輸入的真實分歧輸出」這種實證等級（接差分工具）。停在「可疑」會被開發者以「理論上啦」打發；附上 differ 跑出的兩個不同 host，對方才會修。

## 進階：再往深一層

**把三種樣態做成能進 CI 的規則包。** 審計不該是一次性的人工活動，而該像 [Ch 36](./36-systematic-differential-testing.md) 的差分 CI 一樣常駐。做法是把 grep/Semgrep 規則收進 repo 的 `.semgrep/` 或一個 lint script，在 PR CI 跑；配 baseline（只對新增的命中示警，和 [Ch 36](./36-systematic-differential-testing.md) 同一個可運營性思路）。這樣「有人新寫了一個『驗證用 A parser、連線用 B parser』」的 PR，會在 review 前就被規則標記，把 confusion 的防線前移到寫碼當下。本章那支 `ast` 腳本在這裡是一等公民：只要在有 finding 時回非零 exit code，它就是一個零依賴、能塞進任何 CI 的 gate——對「不准裝 Semgrep／CodeQL」的受限環境特別有用。三者分工：grep 做最粗的快掃、`ast` 守那幾條你最在意又想零依賴的 stack 專屬樣態、Semgrep/CodeQL 跑需要跨函式資料流的重規則。越往右準度越高、依賴越重，按環境取用。

**從「撈樣態」進化到「撈缺失的收斂點」。** 更深一層的審計視角，不是找「哪裡有兩個 parser」，而是找「**哪裡該有一個 single source of truth 卻沒有**」（[Ch 39](./39-defense-strict-parsing.md)）。例如：一個 URL 從入口到使用之間，被幾個函式各自 `urlsplit` 了幾次？理想是**一次**——入口解析成結構化物件，之後全程傳物件、不再傳原始字串。審計時數「同一個原始字串被重新解析幾次」，次數 > 1 就是結構性風險。這把審計從「挑毛病」升級成「驗證架構是否符合 single-source-of-truth 原則」，是 reviewer 能提出的最有價值的意見。

> 橫向對照：[blue_team_dfir](../blue_team_dfir/README.md) 講偵測規則的「低假陽性 + 可運營」設計，和本章把 audit 規則進 CI 的考量完全相通——一條三天兩頭誤報的規則會被 disable，規則的價值等於「命中率 ×（1 − 被關掉的機率）」。寫 confusion audit 規則時，降假陽性（用 Semgrep 的 metavariable 綁關係、而非 grep 亂撈）和降噪一樣是第一要務。

## 動手練習

1. **重建範例 app 並跑三組 grep。** 自己照本章建 `sample_app/avatar.py` 與 `upload.js`，跑三組 grep，對照本章真實輸出。確認你理解每組 grep 撈的是哪個樣態的「端點」。

2. **把 grep 升級成 Semgrep。** 裝 Semgrep（`pip install semgrep`），把本章的 `confusion.yml` 跑在範例 app 上，驗證它只命中「同一個 `$URL` 變數」的真分歧、略過你故意加的「兩個不同變數各自解析」的無害版本。親眼看到 metavariable 綁定的威力。

3. **擴充規則到你的技術棧。** 挑你專案真正用的 HTTP client（`httpx`/`aiohttp`/`fetch`…）和路徑/XML/JSON 函式，各補一條 Semgrep 規則。這是把本章變成你團隊實際能用的 audit 規則包的第一步。

4. **接上差分工具證分歧。** 對範例 app 的樣態 1，把 `urlsplit(url).hostname` 和「requests 實際連到的 host（用 WHATWG 近似）」抽成兩個函式，餵進 [Ch 36](./36-systematic-differential-testing.md) 的 `differential()`，用 `http://169.254.169.254\@cdn.example.com/` 驗證它真的分歧。把「可疑」變成「實證」。

5. **數 single-source-of-truth 違反。** 挑一個你讀得到原始碼的小專案，追一個使用者可控的 URL 或路徑，數它從入口到使用之間被重新解析幾次。次數 > 1 的地方，寫三行說明「為什麼這是結構性風險、該怎麼收斂成一次」。這是 [Ch 39](./39-defense-strict-parsing.md) 防禦原則的審計版預習。

6. **跑本章的 `ast` 偵測器、再騙過它。** 重建 `dualparser.py` 與埋了 `fetch_avatar`／`fetch_other` 的範例，跑一次確認它只報前者。接著把 `fetch_avatar` 改成「先 `u = url`、再 `urlsplit(url)`、最後 `requests.get(u)`」（換個變數名連線），重跑——看它漏報。這個漏報親手畫出了「同函式、純變數」這條窄樣態的邊界，也告訴你什麼時候非得升級到 CodeQL 的跨賦值 data-flow 不可。

## 本章重點整理

- confusion 審計是「找形狀」不是「找髒字」：多半無明確 sink，SAST 的 source→sink 盯不到，要改撈「結構上註定分歧」的樣態。
- 三種核心樣態：① 多個 parser 讀同一輸入（空間錯位）② 先驗證後轉換 / sanitize 輸出被再解析（時間錯位）③ normalize 順序錯（驗證夾在錯誤一側）。
- grep 撈「樣態的端點」、縮範圍，不下判斷；Semgrep 用 metavariable 綁「同一個變數」才能撈到 grep 撈不到的「關係」。
- 不裝 Semgrep 時，純標準庫 `ast` 就能寫「綁同一變數」的最小 linter（本章實跑：只報同函式同變數的真分歧、略過不同變數的無害情況），補那幾條零依賴、想進受限 CI 的 stack 專屬規則；代價是涵蓋窄（跨函式/重新賦值/運算式參數都漏，那時才升級到 CodeQL 的 data-flow）。
- 規則是 stack-specific 的：每個 HTTP client／每種格式各一條，要列舉、版本化、進 CI 配 baseline。
- 審計管線：grep 撈端點 → Semgrep 收關係 → 人判架構 → 差分工具證分歧。沒有單一手段能獨力完成。
- 最高階的審計視角是「數 single-source-of-truth 違反」——同一原始字串被重新解析幾次，>1 即結構性風險。

## 自我檢核

- [ ] 能解釋為什麼主流 SAST 的 source→sink 盯不到多數 confusion 洞。
- [ ] 能說出三種會生出 confusion 的 code 樣態，並各寫一段最小反例。
- [ ] 能說清楚 grep 在 confusion 審計裡的正確定位（撈端點、縮範圍，不下判斷）。
- [ ] 能解釋 Semgrep 的 metavariable 為什麼是撈「關係樣態」的關鍵，舉一個 grep 做不到、它做得到的例子。
- [ ] 能說明為什麼一支純標準庫的 `ast` 腳本就能「綁同一變數」、略過不同變數的無害情況，以及它涵蓋窄在哪（跨函式、重新賦值、運算式參數都漏）。
- [ ] 能把一條靜態命中接上差分工具，從「可疑」推進到「實證分歧」。
- [ ] 能說明審計規則進 CI 時為什麼要配 baseline（可運營性）。
- [ ] 能用「同一原始字串被重新解析幾次」這個指標，把審計從挑毛病升級成驗架構。

## 延伸閱讀

### 官方文件 / 工具

- **[Semgrep 官方文件與 Registry](https://semgrep.dev/docs/)**
  - **讀哪裡**：Pattern syntax（metavariable `$X`、`...` 省略、`pattern-inside`）與 CI baseline 兩節——本章規則用到的全在這。
  - **和本章的關聯**：本章 `confusion.yml` 的語法基礎；Registry 裡 `ssrf`、`xss` 相關規則可當你擴充 stack 規則的範本。
  - **前提知識**：本章 + 基本 YAML。

- **[OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/)**
  - **讀哪裡**：input validation 與 canonicalization 相關章節——它把「normalize 與驗證的先後」當一等公民的審計項，和本章樣態 3 同源。
  - **和本章的關聯**：給你一套人工 review 的 checklist 骨架，可併入本章三樣態。
  - **前提知識**：無。

- **[CodeQL 查詢語言文件](https://codeql.github.com/docs/)**
  - **讀哪裡**：data-flow 與 taint-tracking 查詢的教學——CodeQL 把「同一個值流到兩個地方」寫成資料流查詢，是本章 `ast` 腳本「綁同一變數」的工業級、跨函式版本。
  - **和本章的關聯**：當你要把本章樣態 1 追到「跨函式、經過數次賦值仍是同一個 URL」時，grep/Semgrep/自製 ast 都撈不動，CodeQL 的 data-flow 才是對的工具。
  - **前提知識**：本章 + [code_auditing](../code_auditing/README.md) 的 taint 分析基礎。

### 部落格 / 研究

- **[Confusion Attacks: Exploiting Hidden Semantic Ambiguity in Apache HTTP Server](https://devco.re/blog/2024/08/09/confusion-attacks-exploiting-hidden-semantic-ambiguity-in-apache-http-server-en/)** — Orange Tsai（DEVCORE，2024）
  - **這篇說什麼**：從原始碼層面看出 Apache 模組對 `r->filename` 的多重解讀——是「讀碼找跨元件錯位」的大師級示範。
  - **讀哪裡**：它追 `r->filename` 流經各模組的那幾段——對照本章「同一變數被幾個 parser 讀」的審計訊號。
  - **為什麼值得讀**：讓你看到本章三樣態在工業級 C 程式碼裡的真實長相。
  - **前提知識**：本章 + [Ch 11–16](./11-httpd-request-rec-pipeline.md)。

### 書籍

- **《The Art of Software Security Assessment》** — Dowd、McDonald、Schuh
  - **這本書的定位**：手工 code audit 的聖經，「trust boundaries」與「input handling」兩大主題就是本章樣態的完整論述。
  - **讀哪幾章**：Ch 7（Program Building Blocks）與講 canonicalization／input validation 的章節與本章最相關。

靜態與動態的偵測都齊了，但偵測的終點是防禦。下一章收束全課的防禦原則：single source of truth、嚴格解析、fail closed、normalize 後再驗證——每一條配正例與反例，告訴你這些 confusion 到底該在哪一層、用什麼寫法根除。

→ [Ch 39 防禦：單一真相來源與嚴格解析](./39-defense-strict-parsing.md)
