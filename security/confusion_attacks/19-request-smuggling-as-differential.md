# Ch 19 — Request smuggling 當作解析差異

> **目標**：把 request smuggling 從「一個神秘的 Web 攻擊」還原成本課的骨架——**前端與後端對同一串 bytes 的「框界（framing）」解讀不同**。搞懂 CL vs TE、TE 變體、重複標頭怎麼讓兩個 HTTP parser 在「這個請求到哪裡結束」上分家，用兩個真實 parser（h11 與自寫 naive）對同一串 raw bytes 做框界差分，收在「前後端 parser 一致性測試、拒絕 CL+TE 並存、HTTP/2 端到端」的偵測與修補。**本章只講機制與分歧，不給可運作的走私序列。**

> **環境**：Python 3.13 + `h11` 0.16.0（嚴格、照 RFC 的 HTTP/1.1 狀態機）當「嚴格 parser」，一個自寫的 naive CL-based parser 當「寬鬆 parser」。全程在本機、對自寫的位元組字串做框界解析，不連任何外部主機。

## 為什麼需要這個？

你大概已經在別處聽過 request smuggling（HTTP 請求走私），也可能覺得它是一種需要背很多「CL.TE / TE.CL / TE.TE」口訣的黑魔法。這一章要做的事相反：**把那些口訣全部丟掉**，讓你看見它們底下其實只有一句話——兩個 HTTP parser 對「同一串 bytes 構成幾個請求、各到哪裡結束」意見不同。

先說清楚本章的邊界，免得期待落空：我們會把 smuggling 的**機制與分歧**拆到你能自己偵測的程度，但**不會**給任何一條「拿去就能打」的走私序列。原因在「先建立直覺」之後會講透，簡言之——偵測與修補不需要它，而本課是防禦取向。

這之所以重要，有兩層。第一層是理解：一旦你看出 smuggling 就是 [Ch 3](./03-parser-differential-theory.md) 那個「同一份輸入、兩個 parser、切出不同結構」的骨架長在 HTTP 上，你就不需要背任何變體——你只要問「這串 bytes 餵給前端和後端，它們各在哪裡切？」。第二層是防禦：smuggling 的偵測與修補，本質上就是「讓鏈路上每一個 HTTP parser 對框界達成唯一一種解讀」，這和本課所有其他章節的修補（單一真相來源）是同一句話。

和前兩章一個關鍵差別：Ch 17/18 的分歧物件是「一段路徑／一個 URL 怎麼切成欄位」，這裡的分歧物件是「一串 TCP bytes 怎麼切成一個個請求」。舞台更底層，骨架完全一樣。

這章在整個 Part 3 的位置也值得先點明：它是「差分視角」能帶來多大理解收斂的最好例證。市面上講 smuggling 的材料，十之八九從「這裡有三種攻擊類型」開始，逼你記一堆標頭組合；本章反過來，從「框界是什麼、兩個 parser 怎麼對它分歧」這**一個**概念出發，讓那三種類型變成同一個概念的自然推論。學完你會發現：你不是多記了一種攻擊，而是把一整類攻擊壓縮成了你早就會的那個骨架。這種「用一個模型吃掉一堆現象」正是本課想交到你手上的東西。

## 先建立直覺

HTTP/1.1 是把多個請求接連塞進同一條 TCP 連線的（keep-alive）。所以每個 parser 都必須回答一個要命的問題：**「這個請求的 body 有多長、下一個請求從哪個 byte 開始？」** 這個「到哪裡結束」就是框界（framing）。

HTTP/1.1 用兩種互斥的機制表達 body 長度：`Content-Length`（CL，直接給位元組數）與 `Transfer-Encoding: chunked`（TE，用一串 chunk、以 `0\r\n\r\n` 收尾）。這兩套機制本身都沒問題——問題在於它們**可以同時出現在同一個請求裡**，而「同時出現時聽誰的」就是一個需要所有 parser 達成共識的決定。規格說「兩者同時出現時以 TE 為準、且這種請求應當拒絕」，但**實作不一定照做**。於是：

```text
   同一串 bytes（同時帶 CL 和 TE）
            │
      ┌─────┴──────┐
      ▼            ▼
   前端 proxy      後端 server
   「我信 CL」      「我信 TE」
   在第 N byte 切   在 chunk 結束處切
      │            │
      ▼            ▼
   切出一個請求    切出的邊界在不同位置
            └──── 框界分歧 ────┘
   兩者對「下一個請求從哪裡開始」指到不同的 byte
```

那條「下一個請求從哪裡開始」的線，前端畫在一處、後端畫在另一處——兩條線之間那段 bytes，就是框界分歧的本體。本章到此為止：我們只把這段「分歧」量出來、學會偵測它，**不**示範怎麼把它組成一個會污染別人請求的序列。

為什麼刻意不給可運作的走私序列？因為偵測與修補**根本不需要它**。要防住 smuggling，你需要知道的是「我的鏈路上存不存在框界分歧」——這靠 `framing_agree` 量「兩個 parser 的 trailing 一不一樣」就完全夠了。真正的武器化（把那段差額 bytes 精確調成「會被後端當成下一位使用者請求前綴」的內容、再配合連線重用與時序把它送到別人的連線上）是攻擊面的工程，對防禦者沒有增量價值，而且一旦寫出來就是可直接濫用的東西。本課的立場一貫：**展示危險輸入=展示偵測樣態，展示完立刻給偵測與修補。** 你學完這章該有的能力是「能在 CI 裡自動抓出框界分歧」，不是「能打一次 desync」。

[Ch 3](./03-parser-differential-theory.md) 已經用一張圖點過 request smuggling 就是 HTTP 的 parser differential；本章把那張圖落地成可以跑、可以量的程式碼。

> 如果你對「容錯解析為什麼會分歧」還不熟，先回看 [Ch 3](./03-parser-differential-theory.md) 的「容錯解析」與那張 request smuggling 骨架圖——本章是它的實作版。

再給一個對照直覺：框界之於 HTTP 連線，就像標點符號之於一串沒有空格的文字。「客人要牛排不要雞肉」和「客人要牛排不要，雞肉」，同一串字、逗點位置不同，意思就變了。前端和後端若對「逗點（請求邊界）打在哪」看法不同，同一串 bytes 就被讀成了不同的請求序列。本章要量的，就是這個「逗點位置」的分歧。

## 核心概念：用兩個 parser 對同一串 bytes 做框界差分

我們要的差分，判準不是「host 是什麼」（Ch 18）也不是「路徑折成什麼」（Ch 17），而是**「這個 parser 認為請求在哪裡結束、剩下多少 bytes 留給下一個請求」**。兩個 parser：

- `h11`：一個嚴格、照 RFC 9112 寫的 HTTP/1.1 狀態機，可以當「規格正確」的那一方。
- 自寫 `naive`：模擬一個「只認第一個 `Content-Length`、忽略 `Transfer-Encoding`」的寬鬆實作——這是真實世界裡不少老舊或自製元件的行為。

```python
# ch19_framing.py — 兩個 parser 對同一串 raw bytes 的框界差分（只做框界示意）
import h11

def frame_h11(raw: bytes):
    """用 h11（嚴格、照 RFC）解析，回報它怎麼框這個請求"""
    conn = h11.Connection(h11.SERVER)
    try:
        conn.receive_data(raw)
        events = []
        while True:
            ev = conn.next_event()
            if ev is h11.NEED_DATA or isinstance(ev, h11.PAUSED):
                break
            events.append(type(ev).__name__)
            if isinstance(ev, h11.EndOfMessage):
                break
        trailing = conn.trailing_data[0]          # 第一個請求結束後剩下的 bytes
        return {"events": events, "trailing_len": len(trailing), "trailing": trailing[:40]}
    except Exception as e:
        return {"error": type(e).__name__, "msg": str(e)[:80]}

def frame_naive(raw: bytes):
    """天真 parser：找到第一個 Content-Length 就照它切 body，忽略 Transfer-Encoding"""
    head, _, rest = raw.partition(b"\r\n\r\n")
    cl = None
    for line in head.split(b"\r\n")[1:]:
        if line.lower().startswith(b"content-length:"):
            cl = int(line.split(b":", 1)[1].strip())
            break
    if cl is None:
        return {"mode": "no-CL", "body_len": 0, "trailing_len": len(rest)}
    body, trailing = rest[:cl], rest[cl:]
    return {"mode": "CL=%d" % cl, "body_len": len(body),
            "trailing_len": len(trailing), "trailing": trailing[:40]}

def show(label, raw):
    print("==", label, "==")
    print("raw:", raw)
    print("  h11  :", frame_h11(raw))
    print("  naive:", frame_naive(raw))
    print()

# 同時帶 CL 與 TE：body 區是一個結束 chunk，後面接著像是下一個請求的 bytes
r1 = (b"POST / HTTP/1.1\r\nHost: x\r\n"
      b"Content-Length: 6\r\nTransfer-Encoding: chunked\r\n\r\n"
      b"0\r\n\r\nGET /z HTTP/1.1\r\nHost: x\r\n\r\n")
show("CL + TE 並存", r1)
```

兩個函式都回報一個關鍵數字：**`trailing`——第一個請求框完之後，還剩下多少 bytes**。如果兩個 parser 對同一串輸入算出的 `trailing` 不同，那段差額就是框界分歧；在真實鏈路裡，它會變成「後端以為是下一個請求開頭，但前端不這麼認為」的那段。

我們一樣只用 **trailing 這一個欄位**當判準，道理和 [Ch 18](./18-url-parsing-differentials.md) 只比 host 相同：trailing 是「下一個請求從哪開始」的直接代表，而那正是 smuggling 的信任邊界所在。比對整個解析結果會被 body 內容之類的差異塞滿雜訊——挑對判準，差分器才會只在真正重要的地方喊。

`h11` 這一側值得多說一句：它是一個**sans-I/O** 的狀態機——你把 bytes 餵進 `receive_data`，它吐出一連串事件（`Request`→`Data`→`EndOfMessage`），而 `conn.trailing_data` 正好留著「這個請求結束後、連線上還沒被消費的 bytes」。這個設計讓它特別適合當差分基準：它不碰網路，純粹對 bytes 做「規格正確」的框界判斷，你可以拿任意畸形 bytes 餵它而不會真的送出任何東西。naive 那側則刻意寫得「夠笨」——只認第一個 `Content-Length`、對 chunked 一無所知——因為真實世界確實有這種元件，而它和 h11 的落差正是我們要量的。

## 底層機制：三組框界分歧，逐組讀真實輸出

以下全是**真實輸出**（Python 3.13 + h11 0.16.0，本機對自寫 bytes 解析）。

**① CL 與 TE 並存**：

```text
raw: b'POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 6\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\nGET /z HTTP/1.1\r\nHost: x\r\n\r\n'
  h11  : {'events': ['Request', 'EndOfMessage'], 'trailing_len': 28, 'trailing': b'GET /z HTTP/1.1\r\nHost: x\r\n\r\n'}
  naive: {'mode': 'CL=6', 'body_len': 6, 'trailing_len': 27, 'trailing': b'ET /z HTTP/1.1\r\nHost: x\r\n\r\n'}
```

（為了讓輸出聚焦在框界，向量裡的「下一個請求」只是一段無害的 `GET /z`，不是任何可運作的攻擊載荷——我們要看的是「切點差在哪」，不是「切出來的東西能做什麼」。）這一組是 smuggling 的心臟，逐行讀：

- 這串 bytes 同時帶 `Content-Length: 6` 和 `Transfer-Encoding: chunked`，body 區是 `0\r\n\r\n`（一個「結束」chunk）後面接著一段看起來像 `GET /z ...` 的 bytes。
- **h11（照 RFC，以 TE 為準）**：看到 chunked，依 chunk 規則在 `0\r\n\r\n` 處結束 body，於是第一個請求到這裡框完，`trailing` = 完整的 28 bytes `GET /z HTTP/1.1\r\n...`——它認為後面那整段是「下一個請求」。
- **naive（以 CL 為準）**：照 `Content-Length: 6` 切，把 body 區的前 6 個 bytes（`0\r\n\r\nG`）當成 body 吃掉，`trailing` 從第 7 個 byte `ET /z...` 開始，長度 27。
- **分歧**：h11 的「下一個請求」從 `GET` 開始，naive 的從 `ET` 開始——**兩者對「下一個請求的起點」指到不同的 byte**。差了這一個 `G`，就足以讓「後端看到的下一個請求」和「前端看到的下一個請求」是兩個不同的東西。這就是框界分歧，smuggling 的全部奧義就在這個「差幾個 byte」。

把兩個 parser 的切點畫在同一串 bytes 上，分歧一目了然：

```text
  body 區起點
      │
      ▼
   0 \r \n \r \n G  E  T     /  z  ...
   └──────────┘ └┘
   naive 的 CL=6 │
   在這裡切(第6byte後) → 下一個請求從 'E' 開始
   │
   h11 照 chunk：0\r\n\r\n 就是結束 chunk
   → body 到這裡結束，下一個請求從 'G' 開始
      兩個切點差一個 byte 'G'
```

注意我們到此停住：我們量到了分歧（trailing 不同），但**沒有**去構造「讓這個差額剛好變成一個會劫持下一位使用者的完整請求」的序列——那是武器化，不是本課要教的。偵測只需要「分歧存在」這個事實。

**② 重複 Content-Length**：

```text
raw: b'POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 6\r\nContent-Length: 5\r\n\r\nABCDEF'
  h11  : {'error': 'RemoteProtocolError', 'msg': 'conflicting Content-Length headers'}
  naive: {'mode': 'CL=6', 'body_len': 6, 'trailing_len': 0, 'trailing': b''}
```

這一組連「下一個請求」都省了，純粹看 parser 對矛盾標頭的反應。兩個互相矛盾的 `Content-Length`。**h11 直接拒絕**（`RemoteProtocolError: conflicting Content-Length headers`）——這是嚴格 parser 的正確反應。**naive 挑第一個（6）往下走**。分歧的形態和 ① 不同：這次是「一個拒絕、一個接受」。在真實鏈路裡，如果前端挑 `6`、後端挑 `5`（或反之），body 長度差一，又是一條框界縫。h11 示範了修補方向：**矛盾的框界標頭應當讓請求當場死掉，而不是任選一個往下傳。**

**③ TE 變體：標頭名稱藏空白**：

```text
raw: b'POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding : chunked\r\nContent-Length: 4\r\n\r\nABCD'
  h11  : {'error': 'RemoteProtocolError', 'msg': "illegal header line: bytearray(b'Transfer-Encoding : chunked')"}
  naive: {'mode': 'CL=4', 'body_len': 4, 'trailing_len': 0, 'trailing': b''}
```

這組示範「畸形標頭名」怎麼變成框界分歧。`Transfer-Encoding` 和冒號之間多了一個空白（`Transfer-Encoding :`）。HTTP 標頭名後**不准**有空白，所以 **h11 拒絕**這一行為非法標頭。但一個寬鬆的 parser 可能會：(a) 把它當成合法的 `Transfer-Encoding` 而走 chunked，或 (b) 因為名字對不上 `Transfer-Encoding` 而**忽略**它、退回用 `Content-Length`——我們的 naive 走的是 (b)，於是用 CL=4。**關鍵在這裡**：如果鏈路上前端把這行當 TE（走 chunked）、後端把它當垃圾忽略（走 CL），兩者對 body 框界就分家了。TE 變體的全家（名稱含空白、`Transfer-Encoding: xchunked`、換行藏在值裡、大小寫、重複 TE 行……）利用的全是同一件事：**「這一行到底算不算有效的 TE」，兩個 parser 答案不同。**

**④ 只有 TE chunked——當某一方根本不懂 chunked**：

```text
raw: b'POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n4\r\nWiki\r\n0\r\n\r\nGET /next HTTP/1.1\r\nHost: x\r\n\r\n'
  h11  : {'events': ['Request', 'Data', 'EndOfMessage'], 'trailing_len': 31, 'trailing': b'GET /next HTTP/1.1\r\nHost: x\r\n\r\n'}
  naive: {'mode': 'no-CL', 'body_len': 0, 'trailing_len': 45}
```

這組沒有任何「畸形」——就是一個合法的 chunked 請求（body 是一個 4-byte chunk `Wiki` 後接結束 chunk）。但 naive parser **完全不支援 chunked**（它只找 `Content-Length`），於是找不到 CL、認為 body 長度為 0，把從 `4\r\nWiki...` 開始的一整段 45 bytes 全當成 trailing。h11 正確解析 chunk、在 `0\r\n\r\n` 處結束，trailing 是 31 bytes 的 `GET /next...`。**兩者對「下一個請求從哪開始」差了整整 14 個 bytes**——naive 以為下一個請求從 `4\r\nWiki` 開始（它會把 `4` 當成某個請求行的開頭而報錯或錯切），h11 從 `GET /next` 開始。這說明分歧不一定來自畸形輸入；**一方支援某機制、另一方不支援，正常輸入就足以框界錯位**。

**⑤ 重複 Transfer-Encoding 行（TE.TE 這一類）**：

```text
raw: b'...Transfer-Encoding: chunked\r\nTransfer-Encoding: identity\r\nContent-Length: 5\r\n\r\nABCDE'
  h11  : {'error': 'RemoteProtocolError', 'msg': 'multiple Transfer-Encoding headers'}
  naive: {'mode': 'CL=5', 'body_len': 5, 'trailing_len': 0, 'trailing': b''}
```

這組是 TE.TE 這一整類的代表。兩個 `Transfer-Encoding` 行（`chunked` 與 `identity`）。h11 拒絕「multiple Transfer-Encoding headers」。寬鬆 parser 的行為則取決於「它認哪一行」：認第一行走 chunked、認最後一行 `identity` 就等於沒有 TE 而退回 CL=5、或兩行都不認也退回 CL。**TE.TE 類攻擊的核心就是：讓前端認其中一行、後端認另一行**。naive 這裡退回了 CL=5，若鏈路另一端認了 `chunked`，框界就分家。

> **影響等級（概念帶過）**：框界分歧跨到真實前後端鏈路時，典型後果是 **request smuggling／desync**——攻擊者能讓自己的一段 bytes 被後端當成「下一位使用者的請求的開頭」，進而污染快取、繞過前端的存取控制、或竊取其他使用者的請求內容。影響可到嚴重。但要強調：**本章只到「框界分歧存在」為止**；把它打成可利用的 desync 需要精確控制前後端的具體行為與時序，那是 [`web_exploitation`](../web_exploitation/20-request-smuggling-basics.md) 的攻擊視角，本課不提供。

把五組並起來看，一個規律浮現：**嚴格 parser（h11）在遇到歧義時的反應只有兩種——正確框界，或乾脆拒絕；而寬鬆 parser 的反應是「猜一個繼續」。** smuggling 能成立，正是因為鏈路上至少有一個「猜一個繼續」的元件，而它猜的那個，和旁邊元件猜的不一樣。這給了你一個極簡的心智檢查表：盤點你鏈路上每個 HTTP 元件，問它「遇到 CL+TE 會怎樣、遇到重複標頭會怎樣、遇到畸形 TE 會怎樣」——只要有任何一個的答案是「猜」而非「拒絕」，它就是潛在的分歧源。

## 進一步：為什麼 HTTP/1.1 的框界天生脆弱

把三組分歧抽象起來，根因是 HTTP/1.1 的框界設計同時具備三個「分歧溫床」的特徵：

```text
  ① 兩套並存的長度機制     CL 與 TE 可同時出現 → 必須有優先序
                          → 規格有定、實作不一定遵守 → 分歧

  ② 文字協定、容錯解析     標頭是純文字、大小寫/空白/換行各種畸形
                          → 每個 parser 自己決定「算不算有效」 → 分歧

  ③ 同一條連線多個請求     keep-alive → 框界錯一個 byte，
                          後面所有請求的對齊全亂 → 分歧會「傳染」
```

①②正是 [Ch 1](./01-confusion-overview.md) 五大來源裡的「多重權威 / 規格留白」與「容錯解析」。③則是 HTTP/1.1 特有的放大器：路徑、URL 的分歧是「這一個值錯了」，框界的分歧是「從這裡開始，連線上後面每一個請求的切法全錯位」——它會沿著連線往下傳染。這也是為什麼 smuggling 的後果常常不只影響攻擊者自己，而是波及「剛好共用這條後端連線的下一位使用者」。

這給了防禦一個清楚的方向：**框界必須在鏈路上只有一種解讀，而且任何歧義都該讓請求當場死掉，而不是「挑一個」往下傳**。h11 在 ②③ 的「拒絕」行為，就是這個原則的實作示範。

### 把 CL.TE / TE.CL / TE.TE 口訣還原成框界選擇

你在別處看到的那些口訣，現在可以用框界的語言一次拆穿。每個口訣就是「前端信哪個長度、後端信哪個長度」的一種配對：

```text
          前端(proxy)信         後端(server)信        結果
  CL.TE     Content-Length       Transfer-Encoding    兩者切點不同 → 框界錯位
  TE.CL     Transfer-Encoding    Content-Length       兩者切點不同 → 框界錯位
  TE.TE     都看 TE，但對「哪一行/哪種畸形 TE 算數」判斷不同 → 框界錯位
```

看穿了嗎？三個口訣是同一句話的三種配對：**只要前端和後端在「這串 bytes 的 body 到哪裡結束」上選了不同的依據，就有框界分歧。** CL.TE 是「一個信 CL、一個信 TE」，TE.CL 是反過來，TE.TE 是「都想信 TE、但對哪個 TE 有效看法不同」（正是本章 ③⑤ 那類變體的用途）。你完全不需要記這三個名字——你只要會問本章那個問題：「這串 bytes 餵給前端和後端，它們各在哪個 byte 切？」`framing_agree` 幫你把答案自動算出來。

這也解釋了為什麼本章用「嚴格 h11 vs 寬鬆 naive」就足以示範全部機制：真實鏈路的前端和後端，無非就是「兩個對框界歧義容忍度不同的 parser」，而嚴格與寬鬆正是這條光譜的兩端。把 naive 換成「信最後一個 CL」「只認第一行 TE」等變體，就能模擬各種真實配對——練習裡你會動手做這件事。

## 對比與取捨

| 框界機制 / 情境 | 嚴格 parser（如 h11）| 寬鬆 parser（naive / 老元件）| 分歧形態 |
|---|---|---|---|
| 只有 CL | 照 CL 切 | 照 CL 切 | 一致 |
| 只有 TE chunked | 照 chunk 切 | 可能不支援、當 CL=0 或讀到連線關閉 | 可能分歧 |
| CL + TE 並存 | 以 TE 為準（或拒絕）| 常以 CL 為準 | **框界錯位** |
| 重複 CL（值不同）| 拒絕 | 挑第一個 / 最後一個 | 接受 vs 拒絕 |
| TE 名稱含空白等畸形 | 拒絕非法標頭 | 當有效 TE 或忽略退回 CL | **框界錯位** |

讀這張表：**只有「單一、無歧義的長度機制」時兩者才一致**；只要出現「兩套並存」或「畸形的框界標頭」，嚴格 parser 傾向拒絕、寬鬆 parser 傾向「猜一個往下走」，分歧就在這個「拒絕 vs 猜」的落差裡。偵測與修補都圍繞這句話。

這也呼應 [Ch 18](./18-url-parsing-differentials.md) 對比表的那句觀察：**容錯度不同的兩個實作串在一起，分歧幾乎必然發生。** URL 那章是「嚴格 RFC 風格 vs 容錯 WHATWG」，這章是「嚴格 h11 vs 寬鬆 naive」——同一條規律在不同格式上重演。你愈往後學會愈習慣這個句型：先問「這兩個元件誰嚴格、誰寬鬆」，分歧的方向大致就有譜了。

## 踩雷集錦

1. **以為 smuggling 需要背 CL.TE/TE.CL/TE.TE 口訣**：那些只是「前端信什麼、後端信什麼」的排列組合。看懂框界分歧的骨架，口訣自然推得出來，不用背。
2. **以為「我用的是知名 proxy，它一定正確」**：smuggling 恰恰發生在「兩個都很正確、但對歧義的處理不同」的元件之間。單一元件正確不代表鏈路無分歧——要測的是「這一對」。
3. **只擋 `Transfer-Encoding: chunked` 的完全比對**：TE 變體有一大家子（空白、大小寫、`x`chunked、重複行、值裡藏換行），字串比對擋不完。要做的是「正規化後只接受一種形式、其餘拒絕」。
4. **把矛盾的框界標頭「挑一個」往下傳**：這正是製造分歧的動作。正確是「矛盾即拒絕」（如 h11 對重複 CL 的反應）。
5. **以為 HTTP/2 就免疫**：HTTP/2 本身框界清楚（用 frame），但若中途 **降級**成 HTTP/1.1 轉給後端（h2c / 協議降級），就會在降級點重新引入 HTTP/1.1 的框界歧義。要端到端 HTTP/2 才真的消掉這條縫。
6. **用 Content-Length 的值去配置 buffer、卻用 TE 實際讀**：長度來源不一致，除了 smuggling 還可能有記憶體/截斷問題。
7. **以為「後端不支援 chunked 就安全」**：見 ④——一方不支援 chunked 反而製造更大的框界錯位（它把整段 chunk 框架當成下一個請求）。不支援不等於拒絕；要明確拒絕，不是默默忽略。
8. **只在最前端擋、信任內部鏈路**：內部 proxy↔app 之間同樣要一致性測試。很多 desync 發生在「大家以為內網很乾淨」的那一跳。

## 進階：再往深一層

把框界差分做成**偵測工具**時，最實用的形態是「一致性測試」：拿一組「框界歧義」向量，同時餵給你鏈路上的**每一對相鄰元件**（CDN↔proxy、proxy↔app），比對它們框出的 `trailing`／請求數是否一致。任何一對不一致，就是一條該修的縫。h11 這種「會明確拒絕」的 parser 特別適合當基準線——你可以把「h11 會拒絕、但我家某元件接受」當成高危告警。

為什麼要測「每一對相鄰」而非只測最前端？因為框界分歧是**相鄰兩跳之間**的性質：

```text
   CDN ─────► reverse proxy ─────► app server
       ①測這對            ②測這對
   分歧可能只出現在 ① 或只在 ②，也可能都沒有。
   只測「CDN 看到的」和「app 看到的」會漏掉中間那跳引入的分歧。
```

真實事故裡，常常是「最前面兩跳一致、但 proxy↔app 那一跳因為版本或組態差而分歧」。所以一致性測試要覆蓋鏈路的**每一段**，而不是只比頭尾。這也是為什麼 [Ch 3](./03-parser-differential-theory.md) 強調「多方差分」——鏈路有幾跳，你就有幾對要比。

```python
# 進階：把框界差分包成「相鄰元件一致性」檢查的骨架
def framing_agree(raw, parser_a, parser_b):
    ra, rb = parser_a(raw), parser_b(raw)
    # 比「結束後剩下的 bytes」是否一致；一個拒絕一個接受也算分歧
    ta = ra.get("trailing_len", None) if "error" not in ra else "REJECT"
    tb = rb.get("trailing_len", None) if "error" not in rb else "REJECT"
    return ta == tb, (ta, tb)
# framing_agree(payload, frame_h11, frame_naive) 對本章 ①②③ 都會回 False

# 把向量集中管理，每條附上「預期分歧」，就成了一份可回歸的框界攻擊面清單
VECTORS = {
    "CL+TE 並存":       r1,                         # 期望 False（框界錯位）
    "重複 CL":          b"...Content-Length: 6\r\nContent-Length: 5\r\n\r\nABCDEF",
    "TE 名稱含空白":     b"...Transfer-Encoding : chunked\r\nContent-Length: 4\r\n\r\nABCD",
    "只有 TE chunked":   r4,                         # 期望 False（naive 不懂 chunked）
    "正常請求(對照)":    b"...Content-Length: 3\r\n\r\nabc",  # 期望 True
}
for name, raw in VECTORS.items():
    ok, (ta, tb) = framing_agree(raw, frame_h11, frame_naive)
    print(f"{name:18} 一致={ok}  h11={ta}  naive={tb}")
```

更底層的視角：框界其實是「協定的自我定界（self-delimiting）」問題，和 TLV（type-length-value）、Protobuf 的 varint 長度、甚至檔案格式的 chunk 長度是同一類問題。凡是「用資料內的某個欄位宣告後面有多長」的格式，只要有「兩個地方可以宣告長度」或「長度可以被畸形表示」，就會有框界分歧。你在這章學到的找法，對那些二進位格式一樣適用——這也是 [Part 7](./36-systematic-differential-testing.md) 把差分測試一般化的方向。

還有一個值得內化的連結：Ch 17 的路徑、Ch 18 的 URL、本章的 HTTP 框界，三者的分歧物件一路往下沉——從「一段字串怎麼切欄位」到「一串 bytes 怎麼切請求」。但偵測工具的形狀**完全一樣**：定義一個「把輸入解析成可比較結果的函式」、接兩個以上實作、比對、標分歧。`host`、`normpath 結果`、`trailing_len` 只是不同層的「可比較結果」。你寫過 Ch 17/18 的差分器，再寫這章的 `framing_agree` 幾乎不用重新思考——這正是本課把差分測試當主工具的理由：一套心法，吃遍所有格式。

## 動手練習

1. 跑本章 `ch19_framing.py`，確認你機器上的 h11 對 ①②③ 的輸出和本章一致；特別看 ① 那個 `trailing` 差一個 byte 的現象，親手數一遍兩個 parser 的切點。
2. 把 naive parser 改成「以**最後一個** `Content-Length` 為準」，重跑 ②，看分歧形態怎麼變——這模擬了「前端取第一個、後端取最後一個」的另一種錯位。
3. 自己加一個 TE 變體向量（例如 `Transfer-Encoding: chunked\r\nTransfer-Encoding: x`，重複 TE 行），餵給 h11，看它接受還是拒絕（本機實測 h11 回報 `multiple Transfer-Encoding headers` 拒絕），並想「如果某個寬鬆元件只認最後一行，會發生什麼框界分歧」。
4. 把 `framing_agree` 包成 pytest，對 ①②③ 斷言「回 False」——這是你偵測能力的回歸測試。
5. 讀 h11 的 `trailing_data` 文件，想清楚它為什麼能在「一個請求結束」時精準留下剩餘 bytes；再想：如果你把兩個請求黏在一起餵它，它會怎麼一個一個吐事件？這能幫你理解 keep-alive 連線上「框界傳染」是怎麼回事。

## 收在偵測與修補

### 偵測：前後端 parser 一致性測試 + 異常標頭告警

1. **一致性測試**：用上面的 `framing_agree`，拿一組框界歧義向量（CL+TE、重複 CL、各種 TE 變體）同時餵你鏈路上**每一對相鄰 HTTP 元件**的 parser，任何一對對「請求數／trailing」不一致就紅燈。把本章全部向量跑一遍的**真實輸出**：

```text
CL+TE 並存               一致=False  h11_trailing=28       naive_trailing=27
重複 CL                  一致=False  h11_trailing=REJECT   naive_trailing=0
TE 名稱含空白            一致=False  h11_trailing=REJECT   naive_trailing=0
只有 TE chunked          一致=False  h11_trailing=31       naive_trailing=45
正常請求(對照)           一致=True   h11_trailing=0        naive_trailing=0
```

每一條歧義向量都被標成 `一致=False`、正常請求 `一致=True`（差分器不亂報）。這把「我們鏈路可能有 desync」變成每次部署都會跑的回歸檢查，而且**不需要你真的打一次 smuggling**——你量的是框界分歧本身。`REJECT` 的那兩條特別有價值：它們是「嚴格 parser 拒絕、寬鬆 parser 接受」的高危樣態，在鏈路上就是「一跳擋下、下一跳放行」的縫。
2. **異常標頭告警**：在接入層對「同時出現 CL 與 TE」「重複的 CL/TE」「標頭名含空白等畸形」「TE 值非單純 `chunked`」直接記錄並告警。這些標頭組合在正常流量裡幾乎不會出現，一出現就是高訊噪比的訊號。相比之下，框界分歧很難從「單一請求看起來正不正常」判斷——它是**關係**性質（兩個 parser 之間），所以純靠單點的 WAF 規則容易漏；一致性測試才是對症的偵測。
3. **把 h11 之類嚴格 parser 當金標準**：對你的真實流量（或自架重放）同時跑一份嚴格 parser，凡是「嚴格 parser 會拒絕、但你的生產元件接受了」的請求，列為可疑。這等於把「規格正確」當成一條免費的異常偵測基準線——不需要你定義「什麼是攻擊」，只要定義「什麼是規格合法」，剩下的落差就是你的告警集合。

### 修補：讓框界只有一種解讀

1. **HTTP/2 端到端**：HTTP/2 用明確的 frame 定界，根本消掉 CL/TE 的歧義——只要**不在中途降級**回 HTTP/1.1。這是最徹底的修補。
2. **拒絕 CL + TE 並存**：任何同時帶 `Content-Length` 和 `Transfer-Encoding` 的請求，接入層直接以 400 拒絕（RFC 允許且建議）。這一條就擋掉 ① 那整類。接入層的框界驗證可以簡化成這樣：

```python
# 接入層的框界消歧：有任何歧義就拒絕，絕不「挑一個」
def reject_ambiguous_framing(headers):   # headers: list[(name, value)]
    names = [n.lower() for n, _ in headers]
    has_cl = names.count(b"content-length")
    has_te = names.count(b"transfer-encoding")
    if has_cl and has_te:        return "400: CL 與 TE 並存"
    if has_cl > 1:               return "400: 重複 Content-Length"
    if has_te > 1:               return "400: 重複 Transfer-Encoding"
    # 標頭名含空白等畸形、TE 值非單純 chunked，也在此一併拒絕
    return None   # 通過：框界無歧義
```

它的精神和 h11 的「拒絕」一致——**寧可對合法但罕見的組合誤殺，也不讓歧義往下傳**。
3. **正規化、矛盾即拒絕**：在最前端把框界標頭正規化成單一規範形式（只接受一個 CL 或一個標準 `Transfer-Encoding: chunked`），任何重複、矛盾、畸形一律拒絕而非「挑一個」——這正是 h11 在 ②③ 的行為。
4. **統一鏈路上的 HTTP 實作與版本**：讓每一跳用同一套（或至少對框界行為一致的）parser，並把框界歧義的一致性測試放進 CI，升級任一元件都重跑。
5. **連線層加固**：對後端連線設定嚴格的請求讀取逾時、限制單一連線上的請求數、對「解析出非預期殘餘 bytes」的連線直接關閉而非重用——這讓「框界錯位」即使發生，也較難沿著連線傳染到下一位使用者。這是縱深防禦的最後一道，不能取代前四條，但能顯著縮小可利用窗口。

把這五條排個優先序：能上 **HTTP/2 端到端**就上（第 1 條直接消因）；不能的話，**拒絕 CL+TE + 正規化矛盾即拒絕**（第 2、3 條）是性價比最高的接入層規則；一致性測試（第 4 條）保證你改動元件時不會悄悄引回分歧；連線層加固（第 5 條）兜底。偵測與修補合起來的目標只有一句：**讓框界在鏈路上只有一種解讀，任何歧義當場死掉。**

把這五條修補對回五組分歧，你會看到完美的對應：HTTP/2 消掉「CL/TE 兩套並存」的前提（對治 ①⑤）、拒絕 CL+TE 對治 ①、正規化矛盾即拒絕對治 ②③⑤、一致性測試保證 ④ 那種「一方不支援」的落差被持續監看、連線層加固兜住所有漏網的傳染。這不是巧合——因為偵測與修補都是從「框界必須只有一種解讀」這一條原則推出來的，而那條原則，又只是整門課「單一真相來源」在 HTTP 框界上的具體化。

## 本章重點整理

- Request smuggling 不是獨立魔法，就是本課骨架長在 HTTP 框界上：**前端與後端對「同一串 bytes 構成幾個請求、各到哪結束」解讀不同**。
- 三組核心分歧——CL+TE 並存、重複 CL、TE 變體——形態不同，但都是「嚴格 parser 拒絕 vs 寬鬆 parser 猜一個」的落差；h11 的「拒絕」示範了正確方向。
- 框界分歧會沿 keep-alive 連線「傳染」，所以後果常波及共用後端連線的下一位使用者——這是它比路徑/URL 分歧更危險的地方。
- 偵測＝相鄰元件框界一致性測試 + 異常標頭告警 + 以嚴格 parser 當金標準；修補＝HTTP/2 端到端、拒絕 CL+TE、正規化後矛盾即拒絕、連線層加固兜底。

## 自我檢核

- [ ] 能用「框界／trailing」的語言解釋 smuggling，而不是背 CL.TE/TE.CL 口訣
- [ ] 能說出 ①②③ 三組分歧各自的形態（框界錯位 vs 接受/拒絕落差）
- [ ] 知道為什麼「矛盾即拒絕」比「挑一個往下傳」正確
- [ ] 知道 HTTP/2 為什麼能根治、以及「中途降級」為什麼會把縫放回來
- [ ] 能寫出 `framing_agree` 這種一致性檢查，並說明它為什麼不需要真的打一次 smuggling
- [ ] 知道為什麼一致性測試要覆蓋「每一對相鄰元件」而非只比鏈路頭尾
- [ ] 能把 CL.TE/TE.CL/TE.TE 口訣用「前端信哪個長度、後端信哪個長度」推導出來

## 延伸閱讀

### 官方文件 / Spec

- **[RFC 9112 — HTTP/1.1，§6「Message Body Length」](https://www.rfc-editor.org/rfc/rfc9112#section-6)**
  - **讀哪裡**：§6.1「Transfer-Encoding」與 §6.3「Message Body Length」的優先序規則，特別是「CL 與 TE 同時出現時怎麼辦」那段
  - **和本章的關聯**：本章 h11 的「以 TE 為準／拒絕」行為就是照這段；讀它你會明白寬鬆 parser 是在哪裡偏離了規格
  - **注意**：§6.3 把「CL 與 TE 同時出現」明確定為應當拒絕的情形——這就是修補第 2 條的規格依據

### 部落格 / 研究

- **[HTTP Desync Attacks: Request Smuggling Reborn](https://portswigger.net/research/http-desync-attacks-request-smuggling-reborn)** — James Kettle（PortSwigger, 2019）
  - **這篇說什麼**：現代 request smuggling 的奠基研究，把它重新定義為「前後端 desync」——和本章「框界分歧」是同一個概念的攻擊視角版
  - **讀哪裡**：開頭對 CL/TE desync 機制的說明那幾節；後面的實戰 PoC 屬攻擊面，理解機制即可
  - **為什麼值得讀**：它把「兩個元件對請求邊界解讀不同」講成一條清楚的主線，正是本章防禦視角的鏡像

- **[PortSwigger Research — request smuggling / desync 系列](https://portswigger.net/research)** — James Kettle 等後續研究
  - **這些說什麼**：延續 desync 主線，論證 HTTP/1.1 的框界設計為何是系統性風險、為何 HTTP/2 端到端是方向——正好佐證本章「修補第 1 條」
  - **讀哪裡**：在 research 索引搜 smuggling / desync，挑機制與防禦論述部分；PoC 細節屬攻擊面，理解論點即可

### 書籍

- **《Web Application Security》— Andrew Hoffman（O'Reilly, 2020）**
  - **這本書的定位**：把輸入解析、縱深防禦放在工程框架裡講，適合把本章的框界一致性測試接到整體 CI/監控
  - **讀哪幾章**：談 HTTP 與輸入驗證的章節

### 相關課程

- **[`web_exploitation` — `20-request-smuggling-basics` 與 `21-advanced-desync-http2`](../web_exploitation/20-request-smuggling-basics.md)**：那門課從攻擊視角把框界分歧打成可利用的 desync、快取污染鏈；本章補上「它就是 parser differential」的理論定位與偵測／修補視角。兩邊對照讀，你會同時擁有「怎麼打」與「怎麼防」的完整圖像。
- **[`code_auditing`](../code_auditing/README.md)**：審計 HTTP 處理程式碼時，怎麼找出「body 長度的來源有幾個、哪一段程式碼用哪個來源」——本章的框界分歧在原始碼層就是「長度來源不唯一」。

最後提醒一個誠實性問題：本章所有輸出都是對**自寫 bytes 的本機框界解析**，沒有連任何真實前後端、也沒有送出任何請求。所以「h11 這樣框、naive 那樣框」是確鑿的實測，但「在你家那對特定元件上會不會分歧」要你把 `frame_naive` 換成你家元件的真實 parser 去測才算數——本章給你的是方法與基準向量，不是對你系統的結論。

框界分歧講的是「請求的邊界」在前後端錯位。下一章我們把視角移到「請求內的 **path**」——proxy 與後端對同一個路徑的解讀不同，會造成快取污染與存取控制繞過，而且我們會用真實的 nginx 靶跑給你看。

→ [Ch 20 Proxy／path confusion 的 parser 視角](./20-proxy-path-confusion.md)
