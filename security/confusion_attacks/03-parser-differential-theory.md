# Ch 3 — 解析器差異的理論

> **目標**：把「兩個都對的 parser 為什麼會分歧」從模糊的感覺變成可以講清楚的理論（形式語言、狀態機、容錯解析），搞懂差分測試（differential testing）的定義與它最難的那一步——oracle 問題——並把 [Ch 0](./00-environment-setup.md) 的 `differ.py` 正式架起來、跑出一個真實的 URL host 分歧。

> **環境**：Python 3.13 + Node.js（本章的差分示範讓 Python 的 `urllib` 和 Node 的 WHATWG `URL` 對同一個 URL 各解析一次；在 Windows / WSL 皆可，實測於 CP950 主機）。

## 為什麼需要這個？

[Ch 2](./02-encoding-normalization-history.md) 處理的是「字元被換成另一個字元」。但這門課更大的一塊——(c) 類文法差異——連一個字元都沒被換：同一串 bytes、每個字元都原封不動，兩個 parser 卻把它切成不同的結構。`http://example.com\@evil.com/` 的每個字元瀏覽器和你的後端都看得一模一樣，但一個說 host 是 `example.com`、一個說是 `evil.com`。

這種「沒有任何字元被改，理解卻分岔」的現象，比編碼歧義更反直覺，也更難防，因為你沒有一個「被污染的字元」可以過濾。要在這裡找洞，光靠直覺會迷路——你需要知道「parser 到底在做什麼」「分歧在數學上從哪裡來」，才有辦法系統性地去撞它，而不是瞎試。這一章給的就是那套理論，以及把理論變成自動化訊號的工具。

## 先建立直覺

parser 的工作，是把一條**扁平的字元序列**，重建成一棵**有結構的樹**（或一組有語意的欄位）。你寫 `http://a@b/c`，腦中其實有一棵樹：scheme 是 http、userinfo 是 a、host 是 b、path 是 /c。parser 要從那串字元把這棵樹還原出來。

```text
   字元序列（扁平、一維）
   h t t p : / / a @ b / c
            │
            ▼   parser：決定每個字元屬於哪個欄位
            │
   ┌────────┴────────┐
   scheme: "http"
   userinfo: "a"
   host: "b"
   path: "/c"
```

關鍵在：**從一維序列重建樹，需要一套規則來決定「邊界切在哪」。** 「`@` 之前是 userinfo」「`/` 開始是 path」——這些切分規則就是文法（grammar）。只要兩個 parser 的切分規則有一絲不同，對某些刁鑽輸入，它們就會切出不同的樹。分歧不是誰 bug，是「兩套切分規則在邊角重合度不是 100%」的必然結果。

## 核心概念：形式語言與狀態機

### 文法把「合法輸入」定義成一個集合

形式語言理論（formal language theory）說：一個文法定義了「哪些字串合法」這個集合，以及「合法字串如何對應到結構」。理想世界裡，一份規格給一個文法，所有實作都接受同一個集合、建同一棵樹。分歧不該存在。

分歧其實有兩種，構造 payload 前要先分清是哪一種：

- **合法集合不同（接受性分歧）**：一個 parser 接受的輸入，另一個直接拒絕。例如嚴格 parser 報錯、寬容 parser 放行。這類分歧的 payload 姿勢是「做一個只有一邊肯吃的輸入」。
- **結構不同（解讀性分歧）**：兩個 parser 都接受、都不報錯，但建出不同的樹。`http://example.com\@evil.com/` 兩邊都成功解析，host 卻不同——這是最陰險的一種，因為沒有任何錯誤訊號提示你出事了。

知道你面對的是哪一種，決定你要找「只有一邊肯吃的畸形輸入」還是「兩邊都吃但切法不同的歧義輸入」。兩種都用 `urllib`（RFC 風格）對 `node` 的 WHATWG `URL` 實測看看（同一台 CP950 主機）：

```text
   接受性分歧（一邊吃、一邊吐）：
   'http://exa mple.com/'       urllib: OK host='exa mple.com'   WHATWG: REJECT
   'http://example.com:99999/'  urllib: OK host='example.com'    WHATWG: REJECT

   結構性分歧（都吃、切法不同）：
   'http:/example.com/'         urllib: OK host=None             WHATWG: OK host='example.com'
   'http://0x7f.1/'             urllib: OK host='0x7f.1'         WHATWG: OK host='127.0.0.1'
```

那個 `http://0x7f.1/` 格外值得盯：WHATWG 把它正規化成 `127.0.0.1`（它懂十六進位 IP 的簡寫），urllib 原封不動留著字串 `0x7f.1`。一個用 urllib 做 SSRF 黑名單（檢查「host 不是 127.0.0.1」，看到 `0x7f.1` 放行）、再用瀏覽器式 client 連線（連到 `127.0.0.1`）的系統，這一行就是完整的 localhost SSRF 繞過。接受性分歧（空格、超範圍 port）則適合打「前端寬容放行、後端嚴格或相反」的架構。本章後面的主實測是結構性分歧，因為它最難察覺，但這四行提醒你兩種都要試。

現實世界壞在三個地方，這三個就是 [Ch 1](./01-confusion-overview.md) 「歧義五來源」裡和文法直接相關的那幾個：

- **規格留白（under-specification）**：文法沒把每個字元的歸屬都講死。RFC 3986 沒明說 `\`（反斜線）在 authority 裡算什麼，於是每個實作自己決定。
- **版本分裂（spec drift）**：同一個概念存在不只一份文法。URL 有 RFC 3986 一套、WHATWG 一套，兩套對 `\`、對連續斜線、對 host 結尾的規則不同——這就是本章要實測的分歧來源。
- **容錯解析（tolerant parsing）**：實作為了「別讓使用者看到錯誤」，把不合法輸入「修」成某個合法值，各修各的。這條最毒，單獨開一節講。

### parser 是一台狀態機

多數真實 parser 的核心是一台狀態機（state machine）：讀一個字元、看現在在哪個狀態、決定做什麼動作並轉到下個狀態。WHATWG URL 規格根本就是直接用狀態機寫的——它有「scheme state」「authority state」「host state」「path state」等等，逐字元推進。

```text
   讀到 "http://a\b"，WHATWG 狀態機（special scheme）：
   狀態            讀入   動作
   scheme start    h..p   累積 scheme
   after-scheme    :      確認 scheme=http
   special-auth    /      進入 authority
   authority       /      （第二個斜線）
   authority       a      host 累積 "a"
   authority       \      <== special scheme 下，\ 等同 /！→ 結束 authority，進 path
   path            b      path = "/b"
   → host = "a"，path = "/b"
```

那一行標 <== 的就是分歧的種子：WHATWG 明定「在 special scheme（http/https/ws/wss/ftp/file）裡，`\` 當成 `/`」。而 RFC 3986 風格的 parser（如 Python 的 `urllib`）沒有這條規則。把同一個輸入餵給 RFC 風格的狀態機，看它怎麼走：

```text
   讀到 "http://a\b"，RFC 3986 風格狀態機：
   狀態            讀入   動作
   scheme          http   確認 scheme
   authority start //      進入 authority
   authority       a       authority 累積 "a"
   authority       \       <== \ 不是保留字元，當普通字元累積 → authority = "a\b"
   （沒有 path 分隔符出現，整段 "a\b" 都算 authority）
   → host 大致是 "a\b"（視 userinfo/port 切法而定）
```

兩台狀態機在讀到 `\` 的那一刻做了不同的事：WHATWG 把它當分隔符、結束 authority；RFC 風格把它當普通字元、繼續累積。同一個 `\`，一台切、一台不切，樹就分岔了。這不是誰的 bug，是兩份文法對「`\` 是什麼」本來就沒有共識——規格留白加上版本分裂的疊加。看狀態機層級的差異，比看最終結果更能讓你「預測」還有哪些字元會分歧：任何「一份規格當保留字、另一份當普通字」的字元都是候選，`\`、`#`、`;`、`|` 都值得試。

## 底層機制：容錯解析——Postel's law 的黑暗面

Postel's law（Postel 定律，又稱 robustness principle）說：「對自己送出的要嚴格，對收到的要寬容（be conservative in what you send, be liberal in what you accept）。」這條定律撐起了早期網際網路的互通性，但它是這門課一半漏洞的溫床。

「寬容地接受」在實作上的意思是：**收到不合法輸入時，不要報錯，想辦法把它解讀成某個合法的東西。** 問題是「某個合法的東西」有很多種猜法，每個實作猜得不一樣。於是：

```text
   不合法 / 模稜兩可的輸入
            │
     ┌──────┴──────┐
     ▼             ▼
  parser A 的猜法   parser B 的猜法
  「我猜他是指 X」   「我猜他是指 Y」
     │             │
     ▼             ▼
     X      ≠      Y     ← 分歧，而且兩邊都「沒報錯、都自覺很貼心」
```

嚴格 parser 遇到模稜兩可會直接拒絕（報錯），分歧就不會發生——被拒的輸入根本進不了系統。容錯 parser 把它「修正」後放行，而修正規則沒有標準，所以兩個容錯 parser 幾乎註定在邊角料上分岔。

你其實天天都在用容錯解析的產物：HTML 就是極致的容錯文法。送一段沒關好的標籤進去——

```text
   輸入： <b>粗體 <i>斜體</b> 還是斜體?</i>
          （<b> 和 <i> 交錯巢狀，不合法）
   瀏覽器 A 的「修正」： <b>粗體 <i>斜體</i></b><i> 還是斜體?</i>
   另一個 parser 的修正： <b>粗體 <i>斜體</i> 還是斜體?</b>
          → 同一段字，兩邊補出不同的樹
```

兩個 parser 都不報錯、都自覺很貼心地「幫你把標籤關好」，但關的方式不同，建出的 DOM 樹就不一樣。mutation XSS（[Ch 28](./28-mutation-xss.md)）整類漏洞的根就在這：sanitizer 用它的容錯規則判「乾淨」，瀏覽器用另一套容錯規則補出一棵含 `<script>` 的樹。**這就是為什麼本課的防禦章（[Ch 39](./39-defense-strict-parsing.md)）反覆講「嚴格解析、拒絕歧義」——Postel's law 的寬容，正是攻擊面本身。**

> 橫向對照：HTTP request smuggling（[`web_exploitation`](../web_exploitation/README.md) Part 5，與本課 [Ch 19](./19-request-smuggling-as-differential.md)）是容錯解析分歧的極致——前端 proxy 和後端 server 對「這個 HTTP 請求到哪裡結束」用不同的容錯規則，於是一個請求被切成一個半。那整類攻擊就是本章理論在 HTTP 文法上的實例。

## 進一步：差分測試與 oracle 問題

理論講完，怎麼把它變成能跑的找洞方法？答案是差分測試（differential testing）：**同一份輸入餵給多個實作，比較輸出，不一致就是可疑。**

差分測試的美妙之處，在於它繞過了軟體測試裡最難的問題——oracle 問題（oracle problem）。

```text
   一般測試                      差分測試
   ─────────                    ─────────
   輸入 ──▶ 程式 ──▶ 輸出        輸入 ──┬▶ 程式 A ──▶ 輸出 A
                      │                 └▶ 程式 B ──▶ 輸出 B
                      ▼                              │
            「正確答案是什麼？」              「兩個一樣嗎？」
             ↑ 這就是 oracle 問題            ↑ 不需要知道正確答案！
             （你得先知道對的答案）
```

- **oracle 問題**：要判斷一次執行「對不對」，你得有一個「正確答案的來源（oracle，判準）」。但對複雜 parser，「正確答案」本身可能沒人說得準（規格留白！），寫不出這個 oracle。想想看：`http://example.com\@evil.com/` 的 host「正確」該是什麼？RFC 3986 沒明說、WHATWG 說一套、你的直覺可能又是另一套——根本沒有一個權威能當 oracle。這正是 parser 測試比一般程式難的地方。
- **差分測試的取巧**：它不問「誰對」，只問「兩個一不一樣」。你不需要 oracle，只需要兩個以上的實作當彼此的鏡子。**分歧（diff）本身就是訊號**，不需要先知道正確答案。

這個取巧也是它的極限，務必記住：差分測試能告訴你「這裡有分歧」，不能告訴你「這個分歧能不能利用」。判斷價值（這個分歧有沒有跨過真實信任邊界、能造成什麼後果）仍然是人的工作。這呼應 [Ch 1](./01-confusion-overview.md) 的踩雷 3：**分歧是候選，不是漏洞。**

### 正式架起 differ.py

[Ch 0](./00-environment-setup.md) 給過最小骨架，這裡我們把它擴充成能跨 runtime 比對的版本——讓 Python 的 `urllib`（RFC 3986 風格）和 Node 的 WHATWG `URL`（瀏覽器那套）對同一個 URL 的 host 各解析一次：

```python
# differ_url.py — 跨 runtime 的 URL host 差分測試器
import subprocess
from urllib.parse import urlsplit

def host_urllib(u):                      # RFC 3986 風格（Python 標準庫）
    return urlsplit(u).hostname

def host_whatwg(u):                      # WHATWG URL（瀏覽器 / Node 那套）
    js = ('try{process.stdout.write(new URL(process.argv[1]).hostname)}'
          'catch(e){process.stdout.write("<err>")}')
    return subprocess.run(["node", "-e", js, u],
                          capture_output=True, text=True).stdout

def differential(payload, parsers):
    results = {}
    for name, fn in parsers.items():
        try:
            results[name] = ("ok", fn(payload))
        except Exception as e:
            results[name] = ("err", type(e).__name__)
    distinct = set(results.values())
    return results, (len(distinct) > 1)   # True = 兩個 parser 看法不同 = 可疑

parsers = {"urllib (RFC風格)": host_urllib, "WHATWG (node/瀏覽器)": host_whatwg}
for u in [r"http://example.com\@evil.com/", "http://safe.example/"]:
    res, diff = differential(u, parsers)
    print(repr(u))
    for k, v in res.items():
        print(f"   {k:22} -> {v}")
    print("   =>", "分歧！兩個元件連到不同主機" if diff else "一致")
    print()
```

骨架裡有個刻意的設計值得點出：比對用的是 `set(results.values())` 的大小，而不是「把 A 和 B 拿來逐一相等比較」。這讓它天然支援任意多個 parser——`distinct` 大於 1 就代表「至少有兩個陣營」，不管你丟兩個還是十個 parser。回傳的 `results` 同時保留每個 parser 的原始結果，方便你事後看「誰和誰站一邊」。這個小選擇是後面「多方差分」能直接長出來的原因。

在 CP950 主機上用 `PYTHONIOENCODING=utf-8 python3 differ_url.py` 跑出的**真實輸出**：

```text
'http://example.com\\@evil.com/'
   urllib (RFC風格)         -> ('ok', 'evil.com')
   WHATWG (node/瀏覽器)      -> ('ok', 'example.com')
   => 分歧！兩個元件連到不同主機

'http://safe.example/'
   urllib (RFC風格)         -> ('ok', 'safe.example')
   WHATWG (node/瀏覽器)      -> ('ok', 'safe.example')
   => 一致
```

這七行是整門課 (c) 類的縮影，逐行讀懂它：

- 輸入 `http://example.com\@evil.com/`，每個字元兩邊完全相同，沒有任何編碼轉換。
- `urllib` 把 `\` 當成 authority 裡的普通字元，於是 `example.com\` 整段被當 userinfo（`@` 之前），host = `evil.com`。
- Node 的 WHATWG `URL` 套用「special scheme 下 `\` = `/`」規則，authority 在 `\` 處結束，host = `example.com`，`@evil.com/` 淪為 path。
- 第二個正常 URL 兩邊一致，證明 differ 不會亂報——它只在真分歧時喊。

把它接回 [Ch 1](./01-confusion-overview.md) 的公式：如果一個系統**用 `urllib` 做 SSRF 白名單檢查**（看到 host=`evil.com`，不在白名單，但假設白名單裡有 evil.com 的某種放行邏輯——或反過來，檢查「必須是 example.com」時 urllib 說不是而放行到別的分支），**再用瀏覽器式的抓取器實際連線**（連到 `example.com`），驗證看到的 host 和實際連到的 host 就是兩個不同的值。轉換邊界（兩套 URL 文法）和信任邊界（SSRF 檢查）錯開了，洞就在那條縫裡。[Ch 18](./18-url-parsing-differentials.md) 會把 WHATWG vs RFC 3986 的分歧逐條列出來做成武器。

### 多方差分：分裂線比「是否分歧」更有訊息

真實系統很少只有兩個 parser。把上面那個手寫的 `naive_host`（取 `//` 之後、第一個 `/` 之前、`@` 之後、`:` 之前）也加進來湊成三方，分歧就不再是布林，而是「誰站哪一隊」。實測（同一台 CP950 主機）：

```text
'http://example.com\@evil.com/'
   urllib='evil.com'  WHATWG='example.com'  naive='evil.com'
   分群數: 2 => 2:1 分裂（urllib+naive vs WHATWG）

'http://example.com#@evil.com/'
   urllib='example.com'  WHATWG='example.com'  naive='evil.com'
   分群數: 2 => 2:1 分裂（urllib+WHATWG vs naive）
```

注意兩個 payload 的**分裂線不一樣**：第一個把 WHATWG 孤立出來（`\` 的 special-scheme 規則只有它有），第二個把 naive 孤立出來（`#` 開 fragment 的規則只有手寫版漏掉）。這條分裂線正是攻擊要卡進去的那一刀——你要讓「做信任決策的那個 parser」和「做實際動作的那個 parser」剛好分到不同隊。知道「誰和誰站一邊」，比只知道「有分歧」能直接得多地指向可利用的組態。final project（[Confusion 差分引擎](./final-project-confusion-differ-engine.md)）會把 `differential()` 的回傳從布林升級成這種分群結果。

### 一個你已經熟的例子：request smuggling 就是 HTTP 的 parser differential

把同一套理論套到 HTTP，你會發現 request smuggling 不是什麼新魔法，就是本章的「容錯解析分歧」長在 HTTP 文法上。HTTP 請求的「身體有多長」可以由 `Content-Length` 或 `Transfer-Encoding` 兩個 header 決定，當兩者衝突，規格有優先序但實作不一定遵守：

```text
   同一個請求同時帶 Content-Length: 6 和 Transfer-Encoding: chunked
            │
     ┌──────┴──────┐
     ▼             ▼
   前端 proxy       後端 server
   「我信 CL」       「我信 TE」
   在第 6 byte 切    在 chunk 結束處切
     │             │
     ▼             ▼
   請求 A        請求 A + 半個請求 B   ← 後端多切出來的那半個，
                                       就是攻擊者「走私」進去的
```

兩個元件對「這個請求到哪裡結束」用了不同的容錯規則（一個優先信 CL、一個優先信 TE），於是一個請求在後端被切成一個半——多出來的那半個，下一個使用者的請求會接在它後面。這完全是本章的骨架：同一份 bytes、兩個 parser、切出不同結構。差別只在這裡的「結構」是請求邊界而非 URL 樹。[Ch 19](./19-request-smuggling-as-differential.md) 與 [`web_exploitation`](../web_exploitation/README.md) 的 Part 5 會把它打到可利用，這裡你只要認出它的骨架和 URL 分歧是同一個。

## 對比與取捨

| 找分歧的方式 | 需要什麼 | 強項 | 弱點 |
|---|---|---|---|
| 讀規格比對 | 兩份 spec + 耐心 | 能解釋「為什麼」分歧 | 慢，且實作常不照 spec |
| 差分測試（手挑輸入）| 兩個實作 | 快、不需 oracle、直接證據 | 只覆蓋你想得到的輸入 |
| 差分 fuzzing | 兩個實作 + fuzzer | 自動撞出想不到的輸入 | 分歧爆量，triage 成本高 |
| 單一 parser 的單元測試 | 一個實作 + oracle | 能抓該 parser 自己的 bug | 看不到「元件之間」的分歧 |

讀這張表的重點：差分測試和差分 fuzzing 都不需要 oracle，這是它們能處理「連規格都說不清對錯」的 parser 的原因；代價是它們只告訴你「不一樣」，判斷價值要靠人。單一 parser 的單元測試看不到跨元件分歧——這又一次說明為什麼這類漏洞工具友善度低。[Ch 37](./37-fuzzing-parser-differentials.md) 會把手挑輸入升級成差分 fuzzing，[`advanced_fuzzing`](../advanced_fuzzing/README.md) 則補上 fuzzer 本身的工程。

### 分歧有方向性：哪一邊是驗證、哪一邊是執行

一個常被忽略的細節：分歧是對稱的（A≠B），但可利用性不是。要讓分歧變成漏洞，你得讓它朝「對的方向」倒——**驗證那一側看到的是『安全值』、執行那一側看到的是『危險值』**。

```text
   可利用                          不可利用（方向反了）
   驗證 parser 看到 allowed.com     驗證 parser 看到 evil.com
   執行 parser 看到 evil.com        執行 parser 看到 allowed.com
   → 騙過檢查，打中目標 ✓           → 檢查直接擋下，什麼都沒發生 ✗
```

所以拿到一個分歧後，第一件事是確認「哪個 parser 在系統裡扮演驗證、哪個扮演執行」，再構造輸入讓分歧朝可利用方向倒。同一個 `\` 技巧，在「urllib 驗、瀏覽器執行」和「瀏覽器驗、urllib 執行」兩種架構下，要用的 payload 方向是相反的。這一步 differ 不會幫你做——它只報「不一樣」，倒向哪邊要你對準信任邊界來設計（[Ch 4](./04-attacker-mental-model.md) 的第 4 步）。

## 踩雷集錦

1. **錯誤直覺：「parser 分歧代表其中一個有 bug，修掉那個就好。」** 正確認識：多數分歧裡兩個 parser 都「照自己那份規格做對了」——是規格本身分裂（RFC vs WHATWG）或規格留白。沒有「那個錯的」可修；真正的修法是讓系統裡所有元件用同一個 parser、或在信任決策前把輸入收斂成無歧義形式。

2. **錯誤直覺：「differ 報分歧 = 找到漏洞。」** 正確認識：differ 報的是「轉換邊界候選」。這個分歧要落在一條真實的信任邊界上（有人根據其中一個值做了放行／路由決策，又有人根據另一個值做了實際動作）才是漏洞。本章那個 URL 分歧，只有在「一個元件驗、另一個元件連」的架構下才可利用；兩個都只是展示用的函式時，它什麼也不是。

3. **錯誤直覺：「容錯解析是好的工程實踐，讓系統更穩健。」** 正確認識：對互通性是，對安全是災難。容錯 = 把不合法輸入猜成某個合法值，而猜法沒標準，這正是分歧的源頭。安全邊界上要的是嚴格解析——寧可拒絕也不要猜。Postel's law 的下半句（寬容接受）在安全脈絡下要反著做。

4. **錯誤直覺：「只要兩個 parser 版本一樣，就不會分歧。」** 正確認識：分歧的根源常是「用了不同的文法」，不是「版本舊」。Python urllib 和 Node URL 都是最新版，照樣分歧，因為一個遵 RFC 3986、一個遵 WHATWG。先問「它們遵哪份規格」，比問「它們幾版」更能預測分歧。

5. **錯誤直覺：「差分測試要先知道正確答案才能跑。」** 正確認識：恰恰相反，差分測試最大的價值就是不需要 oracle。你不需要知道 `http://example.com\@evil.com/` 的 host「正確」該是什麼——你只需要兩個實作當彼此的鏡子，不一致就報。這也是它能處理「規格都說不清」的 parser 的唯一原因。

## 進階：再往深一層

差分測試的 triage（分流）才是真正的工程難點。當你用 fuzzer 撞出上千個分歧，絕大多數無害，你需要把它們**歸類**：哪些分歧其實是同一個根因（例如「所有含 `\` 的 host 都分歧」是一條規則，不是上百個獨立 bug）。做法是把輸入「最小化（minimize）」到還能觸發分歧的最短形式，再對最小化結果分群——這把「上千個分歧」收斂成「幾條規則」。最小化的直覺就是「逐段刪，刪到再刪就不分歧為止」：

```text
   原始分歧輸入： http://user:pass@example.com\x41\x42@evil.com:8080/a/b/c?q=1#frag
   逐步刪減（每刪一段都重測是否仍分歧）：
     刪 query/fragment       仍分歧
     刪 path                 仍分歧
     刪 port                 仍分歧
     刪 userinfo (user:pass) 仍分歧
     刪多餘字元              仍分歧
   最小形：           http://a\@b/          ← 再刪就不分歧了
   結論：根因是「\ 在 authority 的歸屬」，上面那串長 payload 和它是同一條規則
```

最小化之後你會發現，剛才那上千個「不同」的分歧，其實收斂成寥寥幾條規則（`\`、`#`、連續斜線……）。對這幾條規則各寫一句根因，比對上千筆原始分歧一筆筆看，省下的是數量級的人力。[Ch 36](./36-systematic-differential-testing.md) 把這套 triage 做成流程。

> 橫向對照：最小化與分群是 fuzzing 工程的核心課題，不是 confusion 專屬。[`advanced_fuzzing`](../advanced_fuzzing/README.md) 講的 test-case minimization（如 delta debugging）與 crash 去重，可以原封不動搬來做分歧去重；差別只在這裡的「有趣訊號」是分歧而非 crash。本課 [Ch 37](./37-fuzzing-parser-differentials.md) 會把兩邊接起來。

另一個深層議題是「多方差分」而非「兩方」。真實系統常有三個以上的 parser 串在一起（CDN → reverse proxy → app server → ORM），這時分歧不是二元的「一樣/不一樣」，而是「哪幾個站一邊、哪幾個站另一邊」。站隊的分界線，往往就是攻擊要卡進去的那一刀——例如 request smuggling 就是要讓「前端」和「後端」對請求邊界站到不同隊。把 `differential()` 的回傳從布林升級成「分群結果」，是 final project（[Confusion 差分引擎](./final-project-confusion-differ-engine.md)）的核心能力之一。

### 只有一個實作怎麼辦：變質測試

差分測試需要兩個以上的實作當鏡子。但有時你只有一個 parser（自家閉源的、或市場上只有一種實作），這時換一招：變質測試（metamorphic testing）。它的訊號不是「兩個實作比對」，而是「同一個實作、對兩個『應該等價』的輸入，給出不等價的輸出」。

```text
   差分測試                        變質測試
   輸入 x ─▶ 實作 A ─▶ 輸出 a      輸入 x  ─▶ 實作 ─▶ 輸出 a
   輸入 x ─▶ 實作 B ─▶ 輸出 b      輸入 x' ─▶ 實作 ─▶ 輸出 b
            比較 a vs b                     （x 與 x' 照某規則應等價）
                                            比較 a vs b
```

舉例：對一個 URL parser，`http://a.com/`、`http://a.com:80/`、`HTTP://A.COM/` 照理都該解析出同一個 host；如果其中某組不一致，就暴露了這個 parser 內部的歸一化 bug。變質關係（metamorphic relation）就是你定義的「哪些輸入該等價」。它補上了差分測試的盲區——當你沒有第二個實作、卻仍想自動找出 parser 的怪異行為時用它。final project 會把這兩招並入同一個引擎。

> 理論興趣可延伸：差分測試在學界叫 differential testing，McKeeman 1998 年的 "Differential Testing for Software" 是源頭；近年把它系統化用在 parser 上的代表作是 Nezha（IEEE S&P 2017），它用「行為不一致」當 fuzzing 的導引訊號，正是本章思路的學術版。變質測試則另有一條獨立的學術脈絡（Chen 等）。延伸閱讀有連結。

## 動手練習

1. **擴充 differ_url.py 的 payload 清單。** 加入 `http://example.com#@evil.com/`、`http://evil.com\.example.com/`、`https://example.com:@evil.com/`。跑之前先用狀態機的角度預測每個 URL 兩邊的 host，再對照真實輸出。（提示：`#` 開始 fragment、`:` 後接 `@` 的空 port，是另外兩套容易分歧的規則。）

2. **加一個第三方 parser。** 在 `parsers` 字典裡加一個你手寫的 `naive_host`（取 `//` 之後、第一個 `/` 之前、`@` 之後、`:` 之前）。現在是三方差分，觀察哪個 payload 讓三方分成 2:1、哪個分成 1:1:1。這是「多方差分」的最小體驗。

3. **把分歧接到信任邊界上（紙上）。** 針對第 1 題裡任一個分歧 URL，寫三句話：哪個元件會拿哪個 host 做白名單檢查？哪個元件會拿哪個 host 實際連線？這個落差能打出 SSRF 嗎？這步練的是「從分歧到漏洞」那一哩路，也是 differ 不會幫你做的那步。

4. **判分歧的方向。** 用 `http://0x7f.1/`（urllib 看到 `0x7f.1`、WHATWG 看到 `127.0.0.1`）這個實測結果，設計兩種相反架構：一種讓它可利用（localhost SSRF 繞過）、一種讓它無害（檢查直接擋下）。寫清楚每種架構裡「誰驗、誰執行」，確認你能主動控制分歧倒向可利用的那一邊——這是本章「分歧有方向性」的動手版。

5. **親手撞上 oracle 問題。** 拿 `http://example.com\@evil.com/`、`http://0x7f.1/`、`http:/example.com/` 三個 URL，在不查任何 parser 的情況下，自己寫下你認為「正確的」host 該是什麼。再去翻 RFC 3986 與 WHATWG，看你的答案和兩份規格各自吻合幾個。你會發現自己也說不出唯一正解——這就是 oracle 問題，也是為什麼差分測試不需要正解反而是優勢。

## 本章重點整理

- parser 的工作是把一維字元序列重建成樹，重建需要「切分規則」（文法）；兩套文法只要在邊角不完全重合，對刁鑽輸入就會切出不同的樹——分歧是必然，不是 bug。
- 分歧的文法級來源：規格留白、版本分裂（RFC vs WHATWG）、容錯解析。容錯解析（Postel's law 的黑暗面）把不合法輸入各自「猜」成合法值，是最毒的一條。
- 差分測試繞過了 oracle 問題：它不問「誰對」，只問「兩個一不一樣」，用多個實作當彼此的鏡子，分歧本身就是訊號。
- 代價是：分歧只是「轉換邊界候選」，能不能利用（是否跨過真實信任邊界）要靠人判斷。分歧 ≠ 漏洞。
- 實測：`http://example.com\@evil.com/` 在 urllib 下 host=`evil.com`、在 WHATWG 下 host=`example.com`，一個字元都沒改，理解卻分岔。
- 分歧有兩種（接受性／結構性）、有方向性（要讓驗證側=安全值、執行側=危險值），多方差分時「分裂線」比「是否分歧」更有訊息。
- request smuggling 不是新魔法，是本章的容錯解析分歧長在 HTTP 文法上；只有一個實作時改用變質測試。

## 自我檢核

- [ ] 能用「一維序列重建成樹」解釋 parser 在做什麼，並說出「切分規則」為何是分歧的種子。
- [ ] 能說出至少三個文法級分歧來源，並各舉一例。
- [ ] 能解釋 oracle 問題，以及差分測試如何繞過它。
- [ ] 能說清楚「容錯解析對互通性是好事、對安全是災難」的理由。
- [ ] 能不看講義重建 `differ.py` 的核心（餵多 parser、比 distinct、回傳 diff 布林）。
- [ ] 能解釋為什麼本章的 URL 分歧只有在「一個元件驗、另一個連」時才是漏洞。
- [ ] 能分辨接受性分歧（一邊吃一邊吐）與結構性分歧（都吃但切法不同），並說出各自的 payload 姿勢。
- [ ] 能解釋分歧的方向性：為什麼同一個技巧在「誰驗誰執行」相反的兩種架構下，payload 方向也相反。
- [ ] 知道只有一個實作時可以改用變質測試，並能定義一組變質關係。
- [ ] 能解釋為什麼最小化與分群能把「上千個分歧」收斂成「幾條規則」，以及它和 fuzzing 去重是同一件事。

## 延伸閱讀

### 論文

- **[Differential Testing for Software](https://www.cs.dartmouth.edu/~mckeeman/references/DifferentialTestingForSoftware.pdf)** — William M. McKeeman（Digital Technical Journal，1998）
  - **核心貢獻**：差分測試的奠基論文，首次系統性提出「用多個實作互為 oracle」的方法。
  - **讀哪裡**：前三節講動機與方法即可；後面編譯器測試的細節可略讀。
  - **和本章的關聯**：本章的 `differential()` 就是這篇思路的最小實作；它解釋了為什麼不需要 oracle。
  - **前提知識**：本章讀完即可，不需要形式方法背景。

- **[NEZHA: Efficient Domain-Independent Differential Testing](https://www.ieee-security.org/TC/SP2017/papers/555.pdf)** — Petsios 等（IEEE S&P，2017）
  - **核心貢獻**：把「行為不一致」當成 fuzzing 的導引訊號，大幅提高撞出 parser 分歧的效率，用在 X.509、ELF 等格式上找出真實 bug。
  - **讀哪裡**：Section 2–3（δ-diversity 的定義與動機）；實驗細節可選讀。
  - **和本章的關聯**：本章手挑輸入的差分測試，升級成自動化就是這篇；[Ch 37](./37-fuzzing-parser-differentials.md) 的技術骨架。
  - **前提知識**：懂基本 fuzzing 概念會更順，沒有也能讀動機。

- **[Metamorphic Testing: A Review of Challenges and Opportunities](https://dl.acm.org/doi/10.1145/3143561)** — Chen 等（ACM Computing Surveys，2018）
  - **核心貢獻**：系統整理變質測試的理論與應用，補上「只有一個實作時怎麼找怪異行為」這條本章只點到的線。
  - **讀哪裡**：前兩節（變質關係的定義與範例）即可；後面的分類綜述可選讀。
  - **和本章的關聯**：本章進階「只有一個實作怎麼辦」的學術依據。
  - **前提知識**：本章讀完即可。

### 推薦研究

- **[A New Era of SSRF — Exploiting URL Parsers in Trending Programming Languages](https://www.blackhat.com/docs/us-17/thursday/us-17-Tsai-A-New-Era-Of-SSRF-Exploiting-URL-Parser-In-Trending-Programming-Languages.pdf)** — Orange Tsai（Black Hat USA 2017）
  - **這篇說什麼**：系統性地比對各語言 URL parser 的分歧，把「同一個 URL 被兩個 parser 解析出不同 host」做成一整套 SSRF 繞過——本章 URL 分歧實測的原始研究級版本。
  - **讀哪裡**：看它整理的那張「各 parser 對同一畸形 URL 的解析結果」對照表，和你用 `differ.py` 跑出來的是同一回事，只是規模更大。
  - **為什麼值得讀**：它是把「parser differential」當成一級攻擊手法的奠基之作，[Ch 18](./18-url-parsing-differentials.md) 的武器庫大半源自它。
  - **前提知識**：本章讀完即可；投影片形式，不需要讀長文的耐心。

### 官方文件 / Spec

- **[WHATWG URL Standard — 4 URL parsing](https://url.spec.whatwg.org/#url-parsing)**
  - **讀哪裡**：「basic URL parser」那段逐狀態的演算法——它字面上就是一台狀態機，本章「`\` 在 special scheme 當 `/`」的規則能在 authority / path state 找到。
  - **和本章的關聯**：本章 Node 側的 host 結果就是照這份規格跑出來的；對照 RFC 3986 即見版本分裂。
  - **前提知識**：本章的狀態機直覺；不需要讀完整份規格。

### 書籍

- **《Compilers: Principles, Techniques, and Tools》（龍書）** — Aho 等（第 2 版）
  - **這本書的定位**：想把「文法、狀態機、剖析」補到底的經典。本課不需要你會寫編譯器，但第 3–4 章能讓你對「文法定義一個語言」這件事有紮實的地基。
  - **讀哪幾章**：第 3 章（詞法分析／有限自動機）、第 4 章（語法分析）前半與本章最相關；LR 剖析的細節是進階，可選。

理論與工具都就位了。下一章我們把視角切回攻擊者：拿到一個真實目標，怎麼系統化地畫出它的資料流、標出每一個轉換邊界與信任邊界，然後一眼看出它們在哪裡錯位。

→ [Ch 4 攻擊者心智模型：找轉換邊界](./04-attacker-mental-model.md)
