# Ch 18 — URL 解析差異：WHATWG vs RFC 3986

> **目標**：把「同一個 URL，兩套規格會解析出不同 host」這件事從 [Ch 3](./03-parser-differential-theory.md) 的一個例子，擴充成一份可以放進 CI 的分歧清單——backslash、多重 `@`、少／多斜線、控制字元、IP 的各種進制——並收在「同一份輸入只用一個權威 parser、解析後比對 host 白名單」這條能擋住 SSRF 入口與開放重導的修補上。

> **環境**：Python 3.13（`urllib.parse`，RFC 3986 風格）與 Node.js v22（WHATWG `URL`，瀏覽器那套），Windows 本機實測；差分器沿用 [Ch 3](./03-parser-differential-theory.md) 的 `differ_url.py`。

## 為什麼需要這個？

URL 看起來是全世界最標準的東西——不就 `scheme://host/path` 嗎？但「URL 到底怎麼解析」**同時存在兩份互不相容的權威規格**：

- **RFC 3986**（2005）：IETF 的 URI 通用語法，用 ABNF 文法定義。Python 的 `urllib`、多數後端 HTTP 函式庫、curl 走的是這套（或它的某種近似）。
- **WHATWG URL Standard**（活文件）：瀏覽器實際怎麼解析 URL 的規格，為了「吞下真實世界各種畸形 URL」而定義了大量容錯規則。瀏覽器、Node、fetch、很多前端與 SSRF 抓取器走這套。

這兩套在「正常」URL 上一致，但在邊角——`\` 算不算分隔符、多個 `@` 誰贏、`http:/` 少一個斜線、`0x7f.0.0.1` 是不是 IP——**給出完全不同的 host**。而 host 恰恰是最常被拿來做信任決策的欄位：SSRF 白名單檢查它、開放重導驗證它、CORS 比對它。當「做檢查的 parser」和「實際連線的 parser」分屬兩套規格，你驗證的 host 和你真正連到的 host 就是兩個不同的值。

這一章要做的，就是把這兩套 parser 的分歧**逐條量出來**，讓你能寫成偵測規則，並想清楚修補該落在哪一層。

為什麼不乾脆「大家都照同一份規格」就好？因為兩份規格各自服務不同需求、也都還活著：後端要的是可預測、可拒絕的嚴格語法（RFC 風格），瀏覽器要的是「使用者貼什麼進網址列都別爆」的極限容錯（WHATWG）。這個張力不會消失，所以「URL 到底怎麼解析」在可見的未來都會是兩套（甚至更多套）並存。既然消不掉，防禦的功課就不是「等規格統一」，而是「在我的系統裡確保只有一套解讀做數，其餘的要嘛不存在、要嘛被拒絕」。

## 先建立直覺

把 URL 想成一張要填的表格，`scheme://userinfo@host:port/path?query#fragment` 是欄位。兩套規格拿到同一串字元，**對「這個字元屬於哪個欄位」的判斷不同**，於是同一串字元被切進不同欄位：

```text
   輸入：http://allow.example\@169.254.169.254/
                             ▲
                             └─ 這個 \ 算什麼？

   RFC 3986（urllib）：\ 是 authority 裡的普通字元
     → userinfo = "allow.example\"   host = 169.254.169.254   ← 連到內網!

   WHATWG（node/瀏覽器）：special scheme 下 \ == /
     → authority 在 \ 處結束   host = allow.example   path = /@169.254.169.254/

            同一串字元，host 欄位填進了不同的值
```

一個系統若**用 urllib 檢查「host 是不是在白名單」**（看到 `169.254.169.254`，不在白名單 → 以為擋住了，或反過來用某種允許邏輯），**再用瀏覽器式抓取器實際連線**（連到 `allow.example`）——或反方向——驗證看到的 host 和實際連到的 host 就分家了。這就是 SSRF 繞過的骨架。

這和 [Ch 17](./17-path-normalization.md) 的路徑分歧是同一回事，只是欄位從「路徑」換成「URL 的 host」：那裡是兩個正規化器對同一段路徑折出不同結果，這裡是兩套 URL 規格對同一串字元切出不同 host。差分測試的找法、「分歧要對準信任邊界」的方向性、「單一權威來源」的修補——三者一字不差地搬過來就能用。你會愈來愈發現，整個 Part 3 其實在用同一把尺量不同的格式。

這張圖要記住的不是某個字元，而是那個問句「**這個字元屬於哪個欄位？**」。URL 的每一類分歧，剝到底都是兩套規格對同一個字元的欄位歸屬判斷不同。往後遇到任何 URL 的怪輸入，你第一反應就該是「它卡在哪兩個欄位的邊界、哪個 parser 會把它切去哪邊」，而不是背答案。

> 如果你對「分歧要朝哪個方向倒才可利用」還沒把握，先回看 [Ch 3](./03-parser-differential-theory.md) 的「分歧有方向性」與 [Ch 4](./04-attacker-mental-model.md) 的第 4 步。本章只負責把分歧**列全**，方向要你對準自己系統的信任邊界。

## 核心概念：用 differ.py 跑出分歧清單

這裡有個工程上的小障礙要先解決：兩套最具代表性的 parser 分別活在 Python（`urllib`，RFC 風格）和 JavaScript runtime（WHATWG `URL`）裡，不在同一個行程。我們沿用 [Ch 3](./03-parser-differential-theory.md) 的做法——用 `subprocess` 叫 Node 當「外部 parser」，把它的結果以 JSON 撈回 Python 比對。這招的好處是你能把**任何**有 CLI/runtime 的 parser 包成一個函式接進來（Go 的 `net/url`、curl 的 `--write-out`、Ruby 的 `URI`…），差分器本身完全不用改——它只認「吃字串、吐可比較結果」的函式。

直接把 [Ch 3](./03-parser-differential-theory.md) 的 `differ_url.py` 擴充成「同時比 scheme / host / port / path」的版本，兩個 parser 是 Python `urllib`（RFC 風格）與 Node 的 WHATWG `URL`：

```python
# ch18_url.py — urllib (RFC3986 風格) vs node WHATWG 的 URL 分歧清單
import subprocess, json
from urllib.parse import urlsplit

def parse_urllib(u):
    s = urlsplit(u)
    return {"scheme": s.scheme, "host": s.hostname, "port": s.port, "path": s.path}

def parse_whatwg(u):
    js = r'''
try {
  const x = new URL(process.argv[1]);
  process.stdout.write(JSON.stringify({scheme:x.protocol.replace(/:$/,''),
      host:x.hostname, port:x.port||null, path:x.pathname}));
} catch(e) { process.stdout.write(JSON.stringify({error:e.constructor.name})); }
'''
    out = subprocess.run(["node", "-e", js, u], capture_output=True, text=True)
    try:
        return json.loads(out.stdout)
    except Exception:
        return {"error": "noparse", "raw": out.stdout}

def differential(payload):
    a, b = parse_urllib(payload), parse_whatwg(payload)
    return a, b, (a.get("host") != b.get("host"))   # host 分歧才是重點
```

驅動它跑一組向量、把分歧印出來：

```python
tests = [
    r"http://allow.example\@169.254.169.254/",   # ① backslash
    "http:/allow.example/",                       # ② 少一斜線
    "http:///allow.example/",                     # ③ 多一斜線
    "http://0x7f.0.0.1/",                         # ④ 十六進位 IP
    "http://0177.0.0.1/",                         # ⑤ 八進位 IP
    "http://2130706433/",                         # ⑥ 十進位整數 IP
    "http:// allow.example/",                     # ⑦ 前導空白
    "http://allow.example@evil.example@target/",  # ⑧ 多個 @
]
for t in tests:
    a, b, diff = differential(t)
    print(repr(t))
    print("   urllib  :", a)
    print("   WHATWG  :", b)
    print("   host 分歧?", "是 <<<" if diff else "否")
```

在 CP950 主機上要用 `PYTHONIOENCODING=utf-8 python3 ch18_url.py` 跑（URL 裡有非 ASCII 字元時，否則主控台編碼會擋）。我們特意只用 **host 欄位**當分歧判準——因為 host 是信任決策用的那個欄位。其他欄位（path、scheme）的分歧另有用途（path 分歧是 Ch 20 的主題），這裡聚焦在「SSRF/重導會看的那個值」。

值得停一下想清楚：為什麼判準選 host 而不是「整個解析結果是否相等」？因為「整個結果相等」會被 path 之類無害的差異（像 `/` vs `/x/`）塞滿雜訊，淹沒真正危險的 host 分歧。差分測試做得好不好，很大一部分在於**挑對比較的粒度**——你要比的是「會做信任決策的那個欄位」，不是「每個 bit 都一樣嗎」。這個「選對判準」的功夫，比寫出差分器本身更需要你對系統的理解，也是 final project 把回傳從布林升級成結構化分群的原因。

## 底層機制：九條分歧，逐條讀真實輸出

跑一整組向量，以下全是**真實輸出**（Python 3.13 + Node v22，Windows 本機）。

**① backslash 當 `/`**：

```text
'http://allow.example\\@169.254.169.254/'
   urllib  : {'scheme': 'http', 'host': '169.254.169.254', 'port': None, 'path': '/'}
   WHATWG  : {'scheme': 'http', 'host': 'allow.example', 'port': None, 'path': '/@169.254.169.254/'}
   host 分歧? 是 <<<
```

WHATWG 在 special scheme（http/https/ws/wss/ftp/file）下把 `\` 正規化成 `/`，所以 authority 在 `\` 處結束，host=`allow.example`，`@169.254.169.254/` 淪為 path。urllib 把 `\` 當 authority 裡的普通字元，於是 `allow.example\` 整段是 userinfo（`@` 之前），host=`169.254.169.254`。**兩套各連到不同主機，而其中一個是雲端 metadata 位址。**

**②③ 少一個 / 多一個斜線**：

```text
'http:/allow.example/'
   urllib  : {'scheme': 'http', 'host': None,          'port': None, 'path': '/allow.example/'}
   WHATWG  : {'scheme': 'http', 'host': 'allow.example','port': None, 'path': '/'}
   host 分歧? 是 <<<

'http:///allow.example/'
   urllib  : {'scheme': 'http', 'host': None,          'port': None, 'path': '/allow.example/'}
   WHATWG  : {'scheme': 'http', 'host': 'allow.example','port': None, 'path': '/'}
   host 分歧? 是 <<<
```

WHATWG 對 special scheme 極度容錯：`http:/x`（一個斜線）和 `http:///x`（三個斜線）都被「修正」成 `http://x/`，host=`allow.example`。urllib 嚴格要求 `//` 才進入 authority，於是 `http:/allow.example/` 的 host 是 `None`、整段變成 path。**一個把 host=None 當「沒有 host、拒絕」、另一個卻連到 `allow.example`——這條縫在「寬鬆前端 + 嚴格後端」或反過來的架構裡都可能被利用。**

**④⑤⑥ IP 的各種進制**：

```text
'http://0x7f.0.0.1/'
   urllib  : host='0x7f.0.0.1'    WHATWG : host='127.0.0.1'    分歧
'http://0177.0.0.1/'
   urllib  : host='0177.0.0.1'    WHATWG : host='127.0.0.1'    分歧
'http://2130706433/'
   urllib  : host='2130706433'    WHATWG : host='127.0.0.1'    分歧
```

WHATWG 的 host parser 內含完整的 IPv4 解析：十六進位片段 `0x7f`、八進位 `0177`、以及把整個 host 當一個三十二位元十進位整數 `2130706433`——**全部正規化成 `127.0.0.1`**。urllib 原樣留著字串、不解讀成 IP。於是「白名單用 urllib 檢查，看到的是字串 `2130706433` 不像任何內網位址 → 放行」，而「抓取器用 WHATWG/作業系統解析，連到 `127.0.0.1`」。這是 SSRF 繞過內網封鎖的經典向量，根因就是兩個 parser 對「這個 host 是不是 IP、是哪個 IP」的解讀不同。

**⑦ 前導空白**：

```text
'http:// allow.example/'
   urllib  : {'scheme': 'http', 'host': ' allow.example', 'port': None, 'path': '/'}
   WHATWG  : {'error': 'TypeError'}
   host 分歧? 是 <<<
```

urllib 把前導空白留在 host 裡（host=`' allow.example'`，注意開頭那個空格），WHATWG 直接拋 `TypeError` 拒絕解析。這也是分歧——一個「容錯接受、帶著髒資料往下走」，一個「乾脆拒絕」。帶空白的 host 往下丟給 DNS 或字串比對時，又是一層新的不確定。

**⑧⑨ 看起來危險、實際兩邊一致的例子**（差分器的「不亂報」證明）：

```text
'http://allow.example@evil.example@target/'   # 多個 @
   urllib  : host='target'       WHATWG : host='target'       host 分歧? 否
'http://allow.example%2f@evil.example/'        # 編碼斜線在 @ 前
   urllib  : host='evil.example' WHATWG : host='evil.example' host 分歧? 否
'http://allow.example\t/path'  (含 tab)
   urllib  : host='allow.example' WHATWG : host='allow.example' host 分歧? 否
```

這三組很重要：**多個 `@` 的情況，兩套都取最後一個 `@` 之後當 host（`target`），並不分歧**；`%2f@` 兩套也都把 `evil.example` 當 host。至於控制字元——Python 的 `urlsplit` 自 3.6 起會**移除** `\t\r\n`，WHATWG 也移除，所以 `allow.example\t/path` 兩邊一致。這些「以為會分歧、實際一致」的結果，正說明差分測試的誠實：**它只在真分歧時喊**。別把「某個字元看起來很邪惡」當成一定有分歧的證據——要用 differ 實測。

**⑩ IDNA / Unicode host 映射**（最隱蔽的一類）：

```text
'http://⓪.example/'          urllib='⓪.example'        whatwg='0.example'
'http://ex\xadample.com/'     urllib='ex\xadample.com'   whatwg='example.com'
'http://100.com。evil.com/'   urllib='100.com。evil.com' whatwg='100.com.evil.com'
'http://0xc0.0xa8.0.1/'       urllib='0xc0.0xa8.0.1'     whatwg='192.168.0.1'
```

這組是另外跑的 IDNA 探測（`host_urllib` / `host_whatwg` 只取 host，向量含非 ASCII，同樣要 `PYTHONIOENCODING=utf-8`）。WHATWG 的 host parser 內含 IDNA / Unicode 映射，urllib 原樣保留字串，於是：

- `⓪`（U+24EA，圈圈零）被 WHATWG 映射成 `0`——視覺上完全不是數字，解析後卻是。
- `ex\xadample.com`（host 中間藏一個軟連字號 U+00AD）被 WHATWG 的 IDNA 映射**整個移除**→ `example.com`。這正是 [Part 1](./06-best-fit-mapping.md) 那個軟連字號在 URL 這一層的化身——同一個「看不見的字元造出不同結果」的骨架。
- `100.com。evil.com` 裡的 `。`（U+3002，全形表意句點）被 WHATWG 當成**標籤分隔符**（等同 `.`）→ `100.com.evil.com`，於是真正的可註冊網域變成 `evil.com`；urllib 看到的卻是一整串當作單一 host。這是 homograph host-split 的根。
- `0xc0.0xa8.0.1` 全十六進位 → WHATWG 解成 `192.168.0.1`（內網！），urllib 原樣。

這一類之所以最毒，是因為 host 白名單若用 urllib 字面比對，`100.com。evil.com` 不等於白名單裡任何項、`⓪.example` 也不像任何已知 host——看起來都「不在白名單、擋掉」或「不危險、放行」，但瀏覽器／抓取器用 WHATWG 解出來的卻是 `evil.com`、`0.example`、`192.168.0.1`。**host 白名單必須在 IDNA 正規化後比，否則你比的是位元組、對方連的是正規化後的網域。**

**⑪ scheme 與無斜線 authority**：

```text
'HtTp://Allow.Example/'              urllib=('http','allow.example')  whatwg='http|allow.example'
'https:example.com/path'             urllib=('https', None)           whatwg='https|example.com'
'javascript:alert(1)//@allow.example/' urllib=('javascript', None)    whatwg='javascript|'
```

scheme 的大小寫兩套都小寫化（一致，`HtTp`→`http`）。但 `https:example.com/path`——scheme 後**沒有** `//`——在 urllib 下被當成「path 式」URL，host=`None`；WHATWG 對 special scheme 容錯，把它救成 `https://example.com/`，host=`example.com`。這又是一個「host=None 被當安全放過、對面卻連到真 host」的縫。而 `javascript:` 這種非 special scheme，兩套都不解出 host——提醒你白名單別只盯 host，scheme 本身（`javascript:`、`data:`、`file:`）就是重導與 XSS 的入口，要一起驗。

> **影響等級（概念帶過）**：以上 host 分歧跨到信任邊界時，典型後果是 **SSRF（騙過白名單連到內網／metadata）** 與 **開放重導（open redirect，驗證通過的 host 其實會把使用者送到攻擊者站）**。後者還常被串進 OAuth token 竊取之類的鏈，但那屬於 [`web_exploitation`](../web_exploitation/README.md) 的攻擊視角，本章只到「這個分歧是入口」為止。

把這十一條分歧歸個類，你會看到它們其實是三種機制的反覆出現：**(a) 分隔符歸屬**（`\`、少/多斜線、`。`——誰算 authority 的邊界）；**(b) 字元層的映射或移除**（IDNA 把 `⓪`→`0`、移除軟連字號、控制字元處理）；**(c) 數值重解讀**（IP 的各種進制）。三類都回到 [Ch 1](./01-confusion-overview.md) 的「規格留白 + 容錯度不同」。認得這三類，你拿到一個沒見過的格式（下一章的 HTTP 框界、Part 4 的 XML）時，就知道該往哪裡找分歧，而不是從零亂試。

## 進一步：為什麼兩套規格註定分歧

WHATWG 不是「RFC 3986 的新版」——它是**為了描述瀏覽器實際行為**而寫的，而瀏覽器的首要目標是「永不因為 URL 畸形就爆掉」。於是它把一大堆 RFC 會拒絕或留白的輸入，定義成「這樣修正」：

```text
   RFC 3986：嚴格文法，不符就是 invalid（但「invalid 怎麼辦」交給實作）
       │
       │  實作為了不爆，各自補容錯 → 各家補得不一樣
       ▼
   WHATWG：把「瀏覽器的容錯」寫成唯一一套明確規則
       → \ 當 /、少斜線補齊、IP 全進制正規化、特定字元移除…
```

關鍵在那句「RFC 把 invalid 怎麼辦交給實作」——這正是 [Ch 1](./01-confusion-overview.md) 五大來源裡的「**規格留白**」。留白的地方，每個實作自己填，填得不一樣就是分歧。WHATWG 把瀏覽器那一套填法標準化了，但後端函式庫多半還停在「RFC + 自家容錯」，於是前端（WHATWG）和後端（RFC 風格）系統性地對不齊。你不是在找某個 parser 的 bug——**你是在找兩套都「對」的規格之間那條結構性的縫**。

再補一個常被忽略的細節：同樣走 WHATWG 的 Node `URL` 和瀏覽器，也不保證在每個邊角都一致（版本差、IDNA 處理差）；同樣走 RFC 風格的 Python `urllib`、Go `net/url`、curl 也各有各的容錯。所以真實系統裡往往不是「兩方」而是「多方」分歧——這就是為什麼 [Ch 3](./03-parser-differential-theory.md) 的骨架用 `distinct` 集合而非兩兩比較，以及 final project 要做成「分群」而非布林。

### 開放重導：同一個 host 檢查的另一面

SSRF 是「伺服器被騙去連內網」，開放重導（open redirect）是「使用者被騙去跳到攻擊者站」——兩者檢查的是同一個欄位（host），利用的是同一類分歧，只是信任邊界的方向相反。典型的重導防護會這樣寫：「只允許跳回我自己的網域」，於是去驗 `Location` 裡那個 URL 的 host 是不是 `allow.example`。

```text
   使用者點的連結：  /redirect?next=https://allow.example\@evil.example/
            │
   後端用 urllib 驗 host → 'evil.example'？不對，等等——
   後端若寫「必須包含 allow.example」或用 startswith 檢查字串，
   看到字串裡有 allow.example 就放行
            │
   瀏覽器收到 Location，用 WHATWG 解 → host = allow.example？
   不——瀏覽器把 \ 當 /，authority 在 allow.example 結束…
```

這裡的重點不是記某個特定 payload，而是**同一組分歧（backslash、`。`、`@`）在重導這個邊界上換個方向就能用**：你要讓「做放行決策的 parser」看到安全 host、「瀏覽器實際跳轉的 parser」看到攻擊 host。偵測與修補和 SSRF 完全相同——單一權威 parser、解析後比對允許清單——所以本章把兩者收在同一套防禦裡。開放重導再往後常被串進 OAuth／token 竊取，那屬於 [`web_exploitation`](../web_exploitation/README.md) 的攻擊鏈，本章止於「分歧是入口」。

## 對比與取捨

| | RFC 3986 風格（urllib / Go / curl）| WHATWG（瀏覽器 / Node / fetch）|
|---|---|---|
| 設計目標 | 精確的語法定義 | 描述瀏覽器實際容錯行為 |
| `\` | authority 裡的普通字元 | special scheme 下等於 `/` |
| `http:/x`、`http:///x` | host=None（不符 `//`）| 修正成 `http://x/` |
| IP 進制（0x/0 開頭/整數）| 原樣字串，不解讀 | 正規化成點分十進位 |
| 畸形 URL | 傾向保留原樣或 host=None | 傾向「修正成某個合法 URL」 |
| 典型角色 | 後端、驗證、HTTP client | 前端、抓取器、重導 |

讀這張表的方式：**容錯度不同的兩套 parser 串在一起時，分歧幾乎必然發生**。愈容錯的那側（WHATWG）愈會把畸形輸入「救」成一個合法 host，愈嚴格的那側（RFC 風格）愈會拒絕或留原樣。你要問的不是「哪套對」，而是「我系統裡驗證用哪套、連線用哪套、它們的容錯度差在哪」。

## 踩雷集錦

1. **用正規表達式解析 URL**：`^https?://([^/]+)/` 這種 regex host 抽取，和真正的 parser 在 `\`、`@`、`#`、空白上全都對不上，是分歧的重災區。永遠用真正的 URL parser。
2. **以為 `urlsplit(u).hostname` 和瀏覽器一致**：它是 RFC 風格，在 backslash、少斜線、IP 進制上和瀏覽器系統性不同。要連線的 host 必須用「和實際連線同一套」的 parser 解出來。
3. **先驗證字串、再交給別的 lib 連線**：驗證用 lib_A 解 host、連線用 lib_B 重新解同一個 URL——兩次解析就是兩次機會分家。要「解一次、拿解完的結構化結果往下傳」，不要讓下游重新 parse 原始字串。
4. **只檢查 host、忘了 scheme**：`javascript:`、`data:`、`file:` 這些非 http scheme 在開放重導裡一樣能打；白名單要連 scheme 一起驗（只允許 `https`）。
5. **把 host=None／空字串當「安全」放過**：`http:/x` 在 urllib 下 host=None，若你的檢查是「host 不在黑名單就放行」，None 會直接過，而 WHATWG 那側卻連到了 `x`。
6. **IDNA／Unicode host**：`⓪.example`、全形字、homograph 會在 IDNA 轉換時又生一層分歧（`ToASCII` 各實作不同）。host 白名單要在 IDNA 正規化後比。
7. **scheme 大小寫與無斜線變體**：`HtTp://` 兩套都小寫化 scheme（一致），但 `https:example.com/path`（scheme 後沒有 `//`）在 urllib 下 host=None、WHATWG 下 host=`example.com`——又是一條「host=None 當安全放過」的縫。別假設「有冒號有 host 名就會被解成 authority」。
8. **把 fragment／query 裡的 host 也拿來信任**：`#@evil.example`、`?next=//evil.example` 這類「host 藏在 fragment/query」的輸入，不同元件決定「authority 到哪結束」的規則不同（[Ch 3](./03-parser-differential-theory.md) 的 `#` 分裂線）。驗證要在完整 parse 後針對 authority 欄位做，別用字串 contains。

## 進階：再往深一層

把分歧接到真實信任邊界時，最毒的組合是 **SSRF 抓取器內部「驗一次、連一次」用了不同 parser**。常見反模式：先用語言內建 `urlparse` 取 host 做 DNS 解析 + 私網 IP 檢查（防 SSRF），檢查通過後，把**原始 URL 字串**交給 `requests`／`curl`／瀏覽器引擎去抓。這中間若兩個 parser 對 host 判斷不同，或中間夾了一次 DNS rebinding（檢查時解到公網 IP、連線時解到內網），防線就穿了。正解是「**解析一次，之後只用解完的 host/IP**」——檢查你準備要連的那個 IP，然後用那個 IP（而非重新解析字串）去連。

```python
# 進階：把分歧做成「同一 host 在兩套 parser 下是否一致」的 CI gate
import sys
def host_consistency_gate(urls):
    bad = []
    for u in urls:
        a, b, diff = differential(u)
        if diff:
            bad.append((u, a.get("host"), b.get("host")))
    for u, ha, hb in bad:
        print(f"[DIFF] {u!r}  urllib={ha!r}  whatwg={hb!r}")
    return 1 if bad else 0   # 非零 = CI 失敗
# 把你系統「驗證用」和「連線用」的兩個真實 parser 接進 differential，
# 餵這組向量；任何一條分歧都讓 build 紅燈。
```

更深一層是 **URL 以外的「位址」也有同樣問題**：Host 標頭、`Forwarded`/`X-Forwarded-Host`、Referer、WebSocket 的 origin、email 位址的 domain 部分、甚至 CSP 的 source list——凡是「字串裡藏著一個 host」的地方，都可能有兩個元件解讀不同。舉例：一個反向代理用某套規則從 `Host:` 標頭取 vhost 做路由，後端應用用另一套規則從同一個標頭取 host 做 CSRF origin 檢查，兩者對 `Host: allow.example:80@evil` 之類輸入的切法不同，就又是一條縫。你在這章學到的找法（列分歧、對準信任邊界、單一權威 parser）對它們全都適用——這也是為什麼本課反覆強調「學的是找法，不是背某個 payload」。

還有一個常被問的：「那我統一用瀏覽器那套 WHATWG parser，前後端都用它，不就沒分歧了？」方向對，但要小心——WHATWG 的「容錯」本身會把畸形輸入救成合法 host，於是你可能**接受了本該拒絕的輸入**。安全的做法不是「挑最容錯的那套」，而是「挑一套、而且對不符預期語意的輸入主動拒絕」（見修補第 4 條）。單一真相來源解決的是「分歧」，拒絕畸形解決的是「容錯把壞輸入救活」——兩者要一起上。

## 動手練習

1. 把本章 `ch18_url.py` 的向量跑一遍，確認你機器上的 Node 版本在 IP 進制、backslash 上的輸出和本章一致；不一致的地方記下來——那本身就是「同走 WHATWG 的不同版本也會分歧」的證據。
2. 加入第三個 parser（例如 Python 的 `yarl` 或 `urllib3.util.parse_url`）湊成三方，看哪些向量是 2:1 分裂、分裂線落在誰身上。
3. 針對 ① 那個 backslash 分歧，在紙上寫三句話：你系統裡哪個元件會拿哪個 host 做白名單？哪個會拿哪個 host 實際連線？這個落差能不能打出 SSRF？（這步差分器不會幫你做。）
4. 把 `host_consistency_gate` 包成一個 pytest 測試，讓它在每次 CI 跑；故意改壞你的白名單檢查（例如從「parse 後比對」退回「對原字串 `in`」），看這個 gate 會不會紅燈抓到你——這是在驗證你的偵測本身有效。

## 收在偵測與修補

### 偵測：把兩套 parser 的分歧列成 CI 檢查

核心偵測就是上面的 `host_consistency_gate`：**把你系統裡「做驗證的 parser」和「做實際動作的 parser」兩個真實實作接進差分器**，餵一組已知分歧向量（backslash、少/多斜線、IP 三進制、前導空白、多 `@`、`%2f@`），任何一條 host 分歧都讓 build 紅燈。這把抽象的「我們可能有 SSRF 繞過」變成一個每次提交都會跑、會明確指出「哪個 URL、兩個 parser 各解成什麼」的自動檢查。練習 C 會把這個 gate 做成完整工具、附上一整張「哪兩個 parser 在哪個向量上分歧」的測試用例表。

要讓這個 gate 真的有用，向量清單要持續長大：把本章 ①–⑪ 當種子，之後每遇到一個新的畸形 URL（線上報告、CVE、自己 fuzz 出來的）就加一條進去，附上「預期哪兩個 parser 分歧」。久了它就變成你團隊對「URL 這個格式在我們系統裡的攻擊面」的活文件——這正是偵測取向的精神：把一次性的發現固化成會持續守望的檢查。

把 `host_consistency_gate` 餵一組向量（含一個正常 URL 當對照）的**真實輸出**：

```text
[DIFF] 'http://allow.example\\@169.254.169.254/'  urllib='169.254.169.254'  whatwg='allow.example'
[DIFF] 'http://2130706433/'  urllib='2130706433'  whatwg='127.0.0.1'
[DIFF] 'http://0xc0.0xa8.0.1/'  urllib='0xc0.0xa8.0.1'  whatwg='192.168.0.1'
gate exit = 1
```

三條分歧全被標出、正常 URL `http://allow.example/` 沒出現在清單（差分器不亂報），`gate exit = 1` 讓 CI 紅燈。這個偵測的威力在於它**不需要你預先知道攻擊 payload**：它量的是「你的兩個 parser 在哪裡分家」，而分家的清單就是你的攻擊面。新版 parser、換了函式庫，重跑一次就知道分歧有沒有變。把 `parse_urllib`／`parse_whatwg` 換成你系統裡**真正用的**那兩個實作（例如驗證層的 Go `net/url` 和抓取層的 libcurl 包裝），這個 gate 就直接貼著你的架構在量。

### 修補：同一份輸入只用一個權威 parser，解析後比對白名單

1. **單一權威 parser**：整個系統對 URL 只用**一套** parser，從驗證到連線都用它解出來的**結構化結果**（host 物件、IP），不要在不同階段用不同 lib 各自重新 parse 原始字串。能用「和實際連線同一套」的 parser 最好——你驗的就是你會連的。
2. **解析後比對白名單，不是對原字串比對**：先 parse 成 host，正規化（IDNA `ToASCII`、小寫、IP 統一成點分十進位），再比對白名單；白名單用**允許清單**（只放行已知安全 host/scheme）而非黑名單。
3. **連 IP 一起定稿**：對 SSRF 防護，解析出 host → 解析 DNS 成 IP → 檢查 IP 不是私網/保留位址 → **用這個已檢查的 IP 連線**（而非重新解析 URL），封掉 parser 分歧與 DNS rebinding 兩條縫。
4. **拒絕而非修正畸形輸入**：含 `\`、少/多於兩個斜線的 authority、host 帶空白或控制字元、非 `https` scheme——在你的語意下若不該出現，直接拒絕，不要試圖「幫它修好」（修好的方向可能正好是攻擊者要的）。

把這四條兜成一個最小驗證器（用**同一個** urllib 解析、scheme 允許清單、IDNA 正規化後比對 host 允許清單）：

```python
from urllib.parse import urlsplit
ALLOWED_HOSTS = {"allow.example", "api.allow.example"}
ALLOWED_SCHEMES = {"https"}
def validate(url):
    s = urlsplit(url)
    if s.scheme.lower() not in ALLOWED_SCHEMES:
        raise ValueError(f"scheme not allowed: {s.scheme!r}")
    host = (s.hostname or "").encode("idna").decode().lower()  # IDNA ToASCII
    if host not in ALLOWED_HOSTS:
        raise ValueError(f"host not in allowlist: {host!r}")
    return host   # SSRF 防護：接著解析此 host 的 IP、擋私網、用「該 IP」連線
```

**真實輸出**：

```text
https://allow.example/x               => OK host = allow.example
http://allow.example/x                => 拒絕: scheme not allowed: 'http'
https://allow.example\@evil.example/x => 拒絕: host not in allowlist: 'evil.example'
https://evil.example/x                => 拒絕: host not in allowlist: 'evil.example'
```

注意第三行：backslash 那個 payload 在 urllib 下 host=`evil.example`，不在允許清單 → 擋下。**關鍵不是 urllib 比較安全，而是「驗證和實際連線都用這同一個 urllib 解出來的 host」**——只要全程用同一套 parser 的結果，backslash 分歧就沒有縫可鑽。危險的從來是「驗證用這套、連線用那套」。

## 本章重點整理

- URL 有兩份互不相容的權威規格：RFC 3986（後端/urllib）與 WHATWG（瀏覽器/Node），在 `\`、斜線數、IP 進制、空白、控制字元上系統性地對同一個 URL 解出不同 host。
- 分歧的根因是「規格留白 + 容錯度不同」，不是某個 parser 的 bug；愈容錯的那側愈會把畸形 URL「救」成一個合法 host。
- 十一條分歧可歸成三機制：分隔符歸屬、字元層映射/移除、數值重解讀——都是「規格留白 + 容錯度不同」的結果。
- 偵測＝把兩個真實 parser 接進差分器做成 CI gate；修補＝單一權威 parser、解析後比對允許清單、對 SSRF 要連「已檢查過的 IP」、對畸形輸入主動拒絕。

## 自我檢核

- [ ] 能解釋 RFC 3986 與 WHATWG 為什麼對 `http://a\@b/` 解出不同 host，而兩者都不算錯
- [ ] 知道 host=None、IP 進制、前導空白各自會在哪一側被怎麼處理，以及哪個方向對 SSRF 危險
- [ ] 能寫出「兩套 parser host 一致性」的 CI gate，並說明它為什麼不需要預知 payload
- [ ] 知道為什麼修補要「解析後比對允許清單 + 連已檢查的 IP」而非對原字串做黑名單
- [ ] 能把十一條分歧歸進「分隔符歸屬／字元映射／數值重解讀」三類，並說出各類的代表向量
- [ ] 理解「統一用最容錯的 parser」為什麼不夠，還要搭配「對畸形輸入主動拒絕」

## 延伸閱讀

### 官方文件 / Spec

- **[WHATWG URL Standard](https://url.spec.whatwg.org/)**
  - **讀哪裡**：「4. URLs」的 host parsing 與「basic URL parser」狀態機，特別是 special scheme 對 `\` 的處理、IPv4 parser（§6.3）
  - **和本章的關聯**：本章每一條「WHATWG 這樣解」的行為都在這份 spec；IPv4 parser 那節解釋了 `0x7f`/`0177`/整數為什麼全變 `127.0.0.1`
- **[RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)**
  - **讀哪裡**：§3「Syntax Components」的 authority / host ABNF；§3.2.1 userinfo（理解 `@` 怎麼切）
  - **注意**：它用 ABNF 定義「合法」，但對「不合法時怎麼辦」留白——那個留白正是分歧的溫床

### 部落格 / 研究

- **[A New Era of SSRF — Exploiting URL Parser in Trending Programming Languages](https://www.blackhat.com/docs/us-17/thursday/us-17-Tsai-A-New-Era-Of-SSRF-Exploiting-URL-Parser-In-Trending-Programming-Languages.pdf)** — Orange Tsai（Black Hat USA 2017）
  - **這篇說什麼**：（簡報）系統性地比較各語言 URL parser 對畸形 URL 的分歧，並接到 SSRF——本章的研究源頭之一
  - **讀哪裡**：它那張「各 parser 對同一畸形 URL 的解析結果」對照表，和你用 `ch18_url.py` 跑出來的是同一回事，只是語言更多
  - **為什麼值得讀**：它示範了「把 parser 分歧對準 SSRF 信任邊界」的完整思路，正是本章偵測／修補要防的東西

### 書籍

- **《Web Application Security》— Andrew Hoffman（O'Reilly, 2020）**
  - **這本書的定位**：把 SSRF、開放重導、輸入驗證放在「縱深防禦」的框架裡講，適合把本章的 parser 層偵測接到整體防禦架構
  - **讀哪幾章**：談 SSRF 與輸入驗證的章節，和本章「解析後比對允許清單」的修補互補

- **[URL confusion vulnerabilities in the wild（Snyk / 各家 CVE 彙整）](https://url.spec.whatwg.org/#goals)**（延伸閱 WHATWG 的 goals 一節理解設計取向）
  - **這段說什麼**：WHATWG 自己說明為什麼要「描述實際行為而非另立標準」——讀它能理解容錯是刻意的設計決策，不是 bug，從而明白分歧為何結構性存在
  - **讀哪裡**：spec 開頭的 Goals，一頁就夠

### 相關課程

- **[`web_exploitation` — SSRF 系列與 `02-http-semantics-parser-discrepancy`](../web_exploitation/02-http-semantics-parser-discrepancy.md)**：那門課從攻擊視角把 URL 分歧打成 SSRF／開放重導的鏈；本章補上「分歧怎麼產生、怎麼偵測、怎麼在 parser 層修掉」的防禦視角，兩邊對照。
- **[`code_auditing`](../code_auditing/README.md)**：審計時怎麼在資料流上標出「URL 被 parse 了幾次、每次用哪個 lib」——多一次 parse 就多一條縫，本章的修補第 1 條就是在壓這個。

（補一句工程提醒：IDNA `encode("idna")` 在 Python 標準庫對某些輸入會拋例外或行為不如 UTS-46 完整，正式環境建議用 `idna` 這個第三方套件做 UTS-46 的 ToASCII；本章為了零相依用標準庫示意。）

把 URL 的 host 分歧搞清楚後，下一章我們把同一套「兩個 parser 對同一串 bytes 切出不同結構」的視角，對準 HTTP 請求本身的**框界（framing）**——request smuggling 其實就是前端與後端對「這個請求到哪裡結束」的解析差異。

→ [Ch 19 Request smuggling 當作解析差異](./19-request-smuggling-as-differential.md)
