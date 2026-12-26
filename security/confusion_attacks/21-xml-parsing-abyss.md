# Ch 21 — XML 解析深淵：entity、DTD、XXE

> **目標**：搞懂 XML 為什麼是歧義的重災區——DTD、內部／外部實體（entity）、實體展開、CDATA、命名空間、編碼宣告、註解這一串「文件自己可以改寫文件」的機制各是什麼。用同一份 XML 餵給四個 Python parser，親眼看它們對「實體要不要展開、外部檔要不要讀」給出完全不同的答案。全章收在怎麼靜態掃出危險的 parser 設定、怎麼用 `defusedxml` 與關閉 DTD／external entity／限制展開把洞補掉。

> **環境**：WSL2 Ubuntu（Python 3.10.12）、`lxml` 6.2.1（libxml2 2.14.6）、`defusedxml` 0.7.1、stdlib `xml.etree.ElementTree`。本章所有輸出都在這台實測。

## 為什麼需要這個？

前面 Part 3 處理的是 URL 與路徑——那些格式頂多幾十個字元、文法相對單純，分歧來自「邊界切在哪」。XML 把難度拉高一個數量級，因為它多了一種前面格式沒有的能力：**文件可以在自己內部定義規則，改寫自己被解讀的方式。**

一份 URL 不會夾帶「請把 `evil` 這個詞展開成一段機密檔內容」的指令。XML 可以。透過 DTD（Document Type Definition，文件類型定義）和 entity（實體），一份 XML 能宣告「`&x;` 代表這一大段文字」「`&y;` 代表去讀 `file:///etc/passwd`」。這等於把一個小小的巨集展開器（macro expander）兼檔案讀取器塞進了資料格式裡。於是「解析一份資料」這個看似無害的動作，在不同 parser 的不同預設值下，可能悄悄變成「讀本機檔」「打外部網路」「把記憶體吃爆」。

這一章要建立的核心認識是：**XML 的歧義不只是「切法不同」，而是「同一份文件，在 A parser 眼裡是靜態資料、在 B parser 眼裡是一段會讀檔的程式」。** 這種分歧特別危險，因為它跨越的不是欄位邊界，而是「資料 vs 程式碼」的邊界——而那條邊界，正是整個 Part 4（XML 簽章、SAML）後面每一個洞的地基。搞懂這一章，你才有辦法在 code review 時一眼認出「這個 parser 的設定是不是把文件當程式在跑」。

## 先建立直覺

把一份 XML 想成一封信，但這封信附了一張「縮寫對照表」（就是 DTD）。信裡寫 `&boss;`，對照表說「`&boss;` 請讀成『總經理王大明』」。收信人照表展開，看到的是展開後的全文。

問題來了：這張對照表**還能寫**「`&secret;` 請去我家書房第三個抽屜，把裡面那張紙的內容抄進來」。一個「乖乖照辦」的收信人會真的跑去抄；一個「我只讀信、對照表我不甩」的收信人則原封不動。同一封信，兩種收信人看到的內容天差地遠——而寄信人（攻擊者）完全控制這張對照表。

```text
   一份 XML 文件
   ┌─────────────────────────────┐
   │ <!DOCTYPE [ 對照表(DTD) ]>   │  ← 文件自己夾帶的「改寫規則」
   │   <!ENTITY x "一段文字">     │     內部實體：展開成文字
   │   <!ENTITY y SYSTEM "file..">│     外部實體：展開成「去讀某個檔/URL」
   │ <root>&x; &y;</root>         │
   └─────────────────────────────┘
            │
      ┌─────┴──────────────────────────┐
      ▼                                 ▼
  parser A：「對照表我照辦」          parser B：「我不碰 DTD」
  &y; → 讀進 file 的內容              &y; → 報錯 / 留空 / 當未定義
      │                                 │
      ▼                                 ▼
  可能讀到本機機密                   只拿到一份乾淨的樹
```

> 如果你對「兩個 parser 對同一份輸入分歧 = 轉換邊界候選」還不熟，先回看 [Ch 3](./03-parser-differential-theory.md) 的「差分測試」節與 [Ch 1](./01-confusion-overview.md) 的歧義五來源。本章是那套理論在 XML 上的第一個大型實例。

## 核心概念：XML 的六種歧義來源

XML 的歧義不是單一機制，而是一疊互相疊加的功能。逐個拆開：

1. **DTD（文件類型定義）**：文件開頭 `<!DOCTYPE ...>` 可以內嵌（internal subset）或指向外部（external DTD）。DTD 裡能定義實體、屬性預設值、甚至透過參數實體（parameter entity）組合出更複雜的展開。它是下面大半歧義的載體。
2. **內部實體（internal entity）**：`<!ENTITY x "文字">`，`&x;` 展開成那段文字。純文字替換，但展開是否發生、發生幾層，各 parser 不同。
3. **外部實體（external entity）**：`<!ENTITY y SYSTEM "file://...">` 或 `http://...`，展開時去讀那個資源。這就是 XXE（XML External Entity，XML 外部實體）的來源——**資料格式搖身變成檔案／網路讀取器**。
4. **實體展開（entity expansion）**：實體可以引用實體，層層放大。十層各引用十次，就是 10^10 次展開——這是 billion laughs（十億個笑，一種阻斷服務手法）的原理。
5. **CDATA 與註解**：`<![CDATA[...]]>` 區塊內的 `<`、`&` 不被當標記；註解 `<!-- -->` 照理被丟棄。但「文字到哪結束、註解怎麼影響相鄰文字」各 parser 處理不同——這條線在 [Ch 24](./24-saml-parser-differential.md) 會變成身分偽冒的關鍵。
6. **命名空間與編碼宣告**：`xmlns` 前綴可以重新綁定、`<?xml encoding=...?>` 宣告可以和實際位元組不符。前者在 C14N（[Ch 22](./22-xml-canonicalization.md)）變成簽章分歧，後者是另一條編碼歧義（呼應 [Ch 2](./02-encoding-normalization-history.md)）。

這一章先用最小實驗把 2、3、4 的 parser 分歧做出來——因為它們最能體現「同一份文件、兩種本質」。

## 底層機制：同一份文件，四個 parser 四種命運

先看內部實體。一份文件宣告 `&greet;` = `HELLO-FROM-ENTITY`，正文用了它。我們把它餵給四個 parser：stdlib `ElementTree`、`lxml` 預設、`lxml` 關閉實體解析、`defusedxml`：

```python
# ch21_entity.py
import xml.etree.ElementTree as ET
import lxml.etree as LET
import defusedxml.ElementTree as DET

doc = '''<?xml version="1.0"?>
<!DOCTYPE note [ <!ENTITY greet "HELLO-FROM-ENTITY"> ]>
<note><msg>&greet;</msg></note>'''

def show(name, fn):
    try:
        print(f"{name:30} -> {fn()!r}")
    except Exception as e:
        print(f"{name:30} -> ERR {type(e).__name__}: {str(e)[:55]}")

show("stdlib ElementTree",          lambda: ET.fromstring(doc).find('msg').text)
show("lxml (預設)",                 lambda: LET.fromstring(doc.encode()).find('msg').text)
show("lxml resolve_entities=False", lambda: LET.fromstring(
        doc.encode(), LET.XMLParser(resolve_entities=False)).find('msg').text)
show("defusedxml",                  lambda: DET.fromstring(doc).find('msg').text)
```

這台 WSL（Python 3.10 / lxml 6.2.1）跑出的**真實輸出**：

```text
stdlib ElementTree             -> 'HELLO-FROM-ENTITY'
lxml (預設)                      -> 'HELLO-FROM-ENTITY'
lxml resolve_entities=False    -> None
defusedxml                     -> ERR EntitiesForbidden: EntitiesForbidden(name='greet', ...
```

四個 parser、四種行為，逐行讀懂：

- **stdlib `ElementTree`**：展開了。Python 底層的 expat 會處理內部子集裡定義的一般實體，所以 `&greet;` 變成文字。
- **`lxml` 預設**：也展開。libxml2 預設 `resolve_entities=True`。
- **`lxml resolve_entities=False`**：不展開，`.text` 是 `None`——實體被保留成一個獨立的 entity reference 節點，文字段落是空的。注意這個 `None`：如果你的取值程式沒料到它，可能把「空」當成某種預設值，又是一條歧義。
- **`defusedxml`**：直接拒絕，丟 `EntitiesForbidden`。這就是防禦函式庫該有的姿態——**遇到歧義來源，不猜、不展開，報錯**。

這四行就是 [Ch 3](./03-parser-differential-theory.md)「接受性分歧」與「解讀性分歧」的疊加：defusedxml 拒收（接受性），其他三個都收但結果不同（解讀性）。

### 外部實體（XXE）：資料格式變成檔案讀取器

把實體從「一段文字」換成「去讀一個檔」，歧義的後果就從「取值不同」升級成「讀到本機機密」。我們在自架環境放一個純本機的假機密檔，宣告一個 `SYSTEM` 外部實體指向它：

> **授權前提**：以下實驗只在你自己機器的暫存目錄建立、讀取、刪除一個假檔，無任何網路、無任何他人系統。這是為了看清各 parser 的預設行為，好寫出偵測與修補——不是攻擊操作。

```python
# ch21_xxe.py（節錄；完整檔在 scratchpad）
secret = os.path.join(tempfile.gettempdir(), "cc_p4_secret.txt")
open(secret, "w").write("TOP-SECRET-LOCAL-FILE")
doc = f'''<?xml version="1.0"?>
<!DOCTYPE r [ <!ENTITY xxe SYSTEM "file://{secret}"> ]>
<r>&xxe;</r>'''

show("stdlib ElementTree",          lambda: ET.fromstring(doc).text)
show("lxml (預設)",                 lambda: LET.fromstring(doc.encode()).text)
show("lxml no_network=True",        lambda: LET.fromstring(
        doc.encode(), LET.XMLParser(no_network=True, resolve_entities=True)).text)
show("lxml resolve_entities=False", lambda: LET.fromstring(
        doc.encode(), LET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)).text)
show("defusedxml",                  lambda: DET.fromstring(doc).text)
```

真實輸出：

```text
stdlib ElementTree                 -> ERR ParseError: undefined entity &xxe;: line 3, column 3
lxml (預設)                          -> ERR XMLSyntaxError: Entity 'xxe' not defined, line 3, column 9
lxml no_network=True               -> 'TOP-SECRET-LOCAL-FILE'
lxml resolve_entities=False        -> None
defusedxml                         -> ERR EntitiesForbidden: EntitiesForbidden(name='xxe', ...)
```

這五行是整個 XXE 問題的縮影，而且有兩個反直覺之處值得盯：

- **stdlib ET 與 lxml 預設都「沒讀檔」**，但理由不同、且不是因為它們安全。ET 的 expat 預設不載入外部定義，於是 `&xxe;` 變成「未定義實體」而報錯；lxml 預設不處理外部 DTD 載入，同樣把它當未定義。**這是現代版本的預設收斂，不代表舊版或其他語言的 parser 也這樣**——Java、PHP、較舊的 libxml2 綁定歷史上預設就會讀。
- **`lxml no_network=True` 反而讀到了檔。** 這是最該記住的一行：`no_network=True` 只擋**網路**，不擋 `file://` 本機讀取；一旦你為了處理某些合法 DTD 而把實體解析和 DTD 載入打開，本機檔就會被讀進來。「我關了網路所以安全」是這裡最常見的誤判。
- **`resolve_entities=False` → `None`**：不展開，安全，但要注意取值端會拿到空值。
- **`defusedxml` 一如預期拒收。**

這就是為什麼 XXE 的影響等級通常標為**高**：任意本機檔讀取（讀設定檔、金鑰、`/etc/passwd`）、SSRF（外部實體指向內網 URL）、在某些組態下甚至能外帶資料。但本課的重點不是打這條鏈——[`web_exploitation`](../web_exploitation/README.md) 從攻擊面講 XXE 的利用——而是**認出「哪個 parser 設定會讓文件變成讀取器」**，這正是下面偵測與修補要做的。

### 實體展開：billion laughs 的放大器

實體能引用實體。看這個「迷你版」（真正的 billion laughs 會做到記憶體爆掉；我們只做四層、看 parser 的反應，不做阻斷服務）：

```python
bomb = '''<?xml version="1.0"?>
<!DOCTYPE lolz [
 <!ENTITY a "aaaaaaaaaa">
 <!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">
 <!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">
 <!ENTITY d "&c;&c;&c;&c;&c;&c;&c;&c;&c;&c;">
]>
<lolz>&d;</lolz>'''
show("lxml 展開後長度(字元)", lambda: len(LET.fromstring(bomb.encode()).text))
show("defusedxml",          lambda: len(DET.fromstring(bomb).text))
```

真實輸出：

```text
lxml 展開後長度(字元)                     -> 10000
defusedxml                         -> ERR EntitiesForbidden: EntitiesForbidden(name='a', ...)
```

四層、每層放大十倍，`d` 展開成 10 × 10 × 10 × 10 = 10000 個字元。把層數加到十層，就是 10^10 ≈ 一百億字元——幾 GB 的記憶體，從一份幾百位元組的文件「長」出來。lxml 在這個小尺寸沒觸發保護（libxml2 有展開上限，尺寸夠大才擋）；`defusedxml` 連第一層都不碰，直接拒收。影響等級：**阻斷服務（DoS）**。這類「輸入小、展開大」的放大器在 [`web_exploitation`](../web_exploitation/README.md) 的 DoS 面也會以不同形式出現。

### CDATA、重複屬性、編碼宣告：剩下三種來源的快照

前面聚焦實體，因為它後果最重。另外三種來源用一個小實驗一次看完，它們的教訓方向不太一樣：

```python
# ch21_cdata.py（節錄）
show("lxml .text", lambda: LET.fromstring(b'<v><![CDATA[<script>&amp;</script>]]></v>').text)
show("ET   .text", lambda: ET.fromstring('<v><![CDATA[<script>&amp;</script>]]></v>').text)
show("lxml dup-attr", lambda: LET.fromstring(b'<a id="1" id="2"/>').get('id'))
show("ET   dup-attr", lambda: ET.fromstring('<a id="1" id="2"/>').get('id'))
show("lxml enc-mismatch", lambda: LET.fromstring(b'<?xml version="1.0" encoding="utf-8"?><v>\xe9</v>').text)
```

真實輸出：

```text
== CDATA ==
lxml .text  -> '<script>&amp;</script>'
ET   .text  -> '<script>&amp;</script>'
== 重複屬性 ==
lxml        -> ERR XMLSyntaxError: Attribute id redefined, line 1, column 17
ET          -> ERR ParseError: duplicate attribute: line 1, column 10
== 編碼宣告 vs 實際位元組不符 ==
lxml        -> ERR XMLSyntaxError: Invalid bytes in character encoding
ET          -> ERR ParseError: not well-formed (invalid token)
```

三個教訓：

- **CDATA**：兩個 parser 都把 `<script>&amp;</script>` 當成**純文字**（inert，惰性），`<` 和 `&` 不被當標記。這本身沒有跨 parser 分歧，但它是一條**跨層**歧義：這段文字在 XML 層是惰性的，一旦被取出來、未經轉義塞進 HTML 再由瀏覽器解析，`<script>` 就「活」了。這正是 Part 5（[Ch 28](./28-mutation-xss.md)）mutation XSS 的前奏——同一段位元組在 XML parser 眼裡是字串、在 HTML parser 眼裡是程式。
- **重複屬性**：兩個 parser 都**拒絕**（well-formedness 規則禁止同名屬性）。記住這個「拒絕」——因為下一個對比章 [Ch 25](./25-json-yaml-differentials.md) 會看到 JSON／YAML 對重複鍵**默默接受、各取一個**。XML 在這一點反而比 JSON 嚴格，這個差異本身就是選型時的安全考量。
- **編碼宣告不符**：宣告 `utf-8` 但塞進一個孤立的 `0xe9`（latin-1 的 é），兩個 parser 都因「無效位元組」拒絕。這呼應 [Ch 2](./02-encoding-normalization-history.md)：編碼宣告和實際位元組是兩回事，嚴格的 parser 會抓這個落差，寬容的則可能猜一個編碼硬解——又是一條歧義種子。

總結：實體是「文件改寫自己」的重災區；重複屬性與編碼不符這兩條，XML 的 well-formedness 幫你擋掉了（值得慶幸，也值得拿來和 JSON/YAML 對比）；CDATA 則提醒你歧義會跨層傳遞。

## 對比與取捨

| parser／設定 | 內部實體 | 外部實體（file://） | 展開炸彈 | 適用情境 |
|---|---|---|---|---|
| stdlib `ElementTree`（expat 預設） | 展開 | 當未定義報錯 | 無專門保護 | 簡單可信輸入；不建議收外部 XML |
| `lxml` 預設 | 展開 | 當未定義報錯 | 有上限 | 方便但語意偏寬；安全邊界上要改設定 |
| `lxml` + `no_network=True` | 展開 | **仍讀本機檔** | 有上限 | 常見的「假安全」組態，別信 |
| `lxml` + `resolve_entities=False`+`load_dtd=False` | 不展開 | 不讀 | 不觸發 | 不需要實體時的硬化基線 |
| `defusedxml` | **拒收** | **拒收** | **拒收** | 安全邊界上的預設首選 |

讀這張表的重點：**「預設沒出事」和「設定成不會出事」是兩回事。** 現代 lxml/expat 的預設在外部實體上收斂了，但只要有人為了某個合法需求打開 `load_dtd` 或 `resolve_entities`，洞立刻回來；而 `no_network=True` 這個看起來很安全的名字，擋不住 `file://`。真正可靠的是「用一個預設就拒絕歧義的函式庫（defusedxml）」或「明確把每個危險開關關死」。

## 踩雷集錦

1. **錯誤直覺：「我的 parser 預設不讀外部實體，所以我安全。」** 預設值會隨版本、語言、綁定方式變。你今天在 lxml 6.2 看到的收斂，在另一個服務的舊 Java `DocumentBuilderFactory` 預設就是會讀。安全要靠**明確的設定**，不是賭預設。
2. **錯誤直覺：「`no_network=True` 就擋住 XXE 了。」** 上面實測打臉：它只擋網路，`file://` 本機讀取照走。要擋本機讀取得關掉實體解析／DTD 載入，或換 defusedxml。
3. **錯誤直覺：「billion laughs 需要很長的文件。」** 相反，它的威力正是「幾百位元組展開成幾 GB」。靠檔案大小上限擋不住它，要靠展開次數／展開後總長度的上限。
4. **邊界情況：`resolve_entities=False` 讓 `.text` 變 `None`。** 取值端若沒處理，可能把空值當成某個預設，製造出新的歧義。關實體解析後務必檢查取值邏輯對 `None` 的反應。
5. **安全問題：同一份文件在「驗證用 parser」和「業務用 parser」設定不同。** 驗證端用 defusedxml 判「這份 XML 乾淨」，業務端用 lxml 預設真正解析——兩者對實體的處理不同，驗證就白做了。這是 [Ch 24](./24-saml-parser-differential.md) 整章的主題，根就在這裡。

## 進階：再往深一層

真正陰險的 XXE 變體是**參數實體（parameter entity，`%name;`）加上 out-of-band 外帶**。一般外部實體要把讀到的內容放回文件正文、再想辦法讓它顯示出來（in-band）；當錯誤訊息被壓掉、正文不回顯時，攻擊者改用參數實體在 DTD 裡組出一個「把讀到的檔內容拼進一個指向自己伺服器的 URL」的實體，解析時 parser 主動把資料送出去（blind / OOB XXE）。

本課不示範這條鏈的可運作版本——它需要外部主機、屬於攻擊操作。但你要認得它的**偵測樣態**：DTD 裡出現參數實體（`<!ENTITY % ...>`）、實體定義裡字串拼接出 `http://` 或 `file://`、或引用了外部 DTD（`SYSTEM "http://..."`）。這些在靜態掃描裡都是高危訊號。

```text
   偵測樣態（出現這些 = 這份 XML 想把 parser 當讀取器用）：
     <!DOCTYPE ... SYSTEM "http://...">       外部 DTD
     <!ENTITY % ... SYSTEM "...">             參數實體 + 外部來源
     <!ENTITY x SYSTEM "file://...">          外部一般實體
     <!ENTITY x SYSTEM "http://...">          外部一般實體（SSRF/OOB）
     實體定義裡出現 &#x...; 或字串拼接 URL    OOB 外帶的組裝
```

> 橫向對照：XXE 的「讓伺服器主動去連一個 URL」本質上是 SSRF（[`web_exploitation`](../web_exploitation/README.md) 有專章）。同一個 `file://` vs `http://` 的 scheme 歧義，和 [Ch 18](./18-url-parsing-differentials.md) 的 URL parser 分歧是同一條線——攻擊者控制 parser 要去連哪裡。

## 動手練習

1. **改 scheme 看差異。** 把 `ch21_xxe.py` 的外部實體從 `file://` 改成 `http://127.0.0.1:1/`（一個一定連不上的埠），比較各 parser 是「報連線錯誤」還是「當未定義」。前者代表它真的會發網路請求（SSRF 風險存在），後者代表它根本不碰外部。
2. **把炸彈加到真會被擋的尺寸。** 把 `bomb` 的層數從四層加到八、九層，觀察 lxml 在哪一層開始丟展開上限的錯誤（而不是真的吃爆記憶體）。記下它的預設上限訊息長怎樣——這就是你之後在日誌裡要抓的偵測字串。
3. **寫一個最小靜態掃描器。** 用正則或字串比對，對一批 `.xml` 檔標出含 `<!DOCTYPE`、`<!ENTITY`、`SYSTEM`、`PUBLIC`、`<!ENTITY %` 的檔案並分級。這是下面「偵測」小節的雛形，練習 D 會把它做完整。

## 偵測與修補

**偵測（靜態掃 parser 設定 + 掃文件樣態）**：

- **掃程式碼裡的 parser 建構點**。危險訊號：`lxml.etree.XMLParser(...)` 出現 `resolve_entities=True`、`load_dtd=True`、`no_network=False`，或 Java 的 `DocumentBuilderFactory` 沒呼叫 `setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)`。把這些寫成 grep／semgrep 規則放進 CI，呼應 [Ch 38](./38-confusion-in-code-audit.md) 的審計流程。
- **掃進來的文件**。在信任邊界上，對收到的 XML 先做一次「含不含 DTD／實體」的檢查：出現 `<!DOCTYPE`、`<!ENTITY`、`SYSTEM`、`PUBLIC`、參數實體 `<!ENTITY %` 就標記或拒收。這等於把 WAF 的思路（知道惡意樣態才寫得出規則）用在資料層。
- **差分偵測**：拿同一份輸入餵「你的業務 parser」和「defusedxml」，若 defusedxml 拒收而業務 parser 收下，代表你的 parser 正在處理一個含歧義來源的文件——這個分歧本身就是警報。這是 [Ch 3](./03-parser-differential-theory.md) 差分測試在 XML 上的直接應用，練習 D 會實作。

**修補（在正確的層級把歧義關死）**：

- **預設用 `defusedxml`**（Python），或等價的硬化設定。它的設計哲學正確：遇到 DTD／實體就拒絕，不猜。
- **若必須用 lxml**，明確關死每個開關：`XMLParser(resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False)`。記住 `no_network=True` 不夠，`load_dtd=False` 與 `resolve_entities=False` 才是擋本機讀取與展開的關鍵。
- **限制實體展開**：若業務真的需要內部實體，設定展開次數／展開後總長度上限，擋 billion laughs。
- **最乾淨的修補是改格式**：若這份資料不需要 XML 的表達力，用 JSON（[Ch 25](./25-json-yaml-differentials.md) 會說 JSON 也有自己的歧義，但沒有「文件改寫自己」這種機制）。能不收外部 XML 就不收。
- **統一 parser**：確保「驗證用」和「業務用」是同一個 parser、同一組設定——否則踩雷 5 的分歧會讓前面的硬化全部失效。

## 本章重點整理

- XML 的歧義比 URL 深一個層級：透過 DTD 與實體，**文件能改寫自己被解讀的方式**，把「解析資料」變成「讀檔／連網／吃記憶體」。
- 六種來源：DTD、內部實體、外部實體（XXE）、實體展開（billion laughs）、CDATA／註解、命名空間／編碼宣告。
- 實測四個 parser 對同一份文件分歧：stdlib ET 與 lxml 預設展開內部實體、對外部實體當未定義報錯；`lxml no_network=True` **仍讀本機 `file://`**；`defusedxml` 一律拒收。
- 「預設沒出事」≠「設定成不會出事」；`no_network=True` 是最常見的假安全。
- 影響等級：XXE＝高（本機檔讀取／SSRF），billion laughs＝DoS。本課只講原理與偵測，不打鏈。
- 修補核心：用 defusedxml 或把 `load_dtd`／`resolve_entities` 關死；統一驗證端與業務端的 parser。

## 自我檢核

- [ ] 能說出 XML 歧義為什麼比 URL 歧義「深一層」（文件可改寫自己）。
- [ ] 能解釋內部實體、外部實體、參數實體的差別，與各自的影響等級。
- [ ] 能說明為什麼 `no_network=True` 擋不住 `file://` 本機讀取。
- [ ] 能寫出一組 lxml 的硬化參數，並解釋每個參數擋的是什麼。
- [ ] 知道 billion laughs 靠「展開次數上限」而非「檔案大小上限」來擋。
- [ ] 能設計一個差分偵測：用 defusedxml 當鏡子，標出業務 parser 收下了含歧義來源的文件。

## 延伸閱讀

### 官方文件 / Spec

- **[defusedxml（PyPI / GitHub README）](https://pypi.org/project/defusedxml/)**
  - **讀哪裡**：README 開頭的攻擊清單（entity expansion、external entity、DTD retrieval）與對照各 stdlib parser 的危險表格——它把本章四個 parser 的行為整理成一張權威對照表。
  - **和本章的關聯**：本章的實測就是這張表的縮小版；修補小節的首選就是它。

- **[lxml FAQ — Threats / parser options](https://lxml.de/FAQ.html#how-do-i-use-lxml-safely-as-a-web-service-endpoint)**
  - **讀哪裡**：「How do I use lxml safely」那段，列出 `resolve_entities`、`no_network`、`load_dtd`、`huge_tree` 各自的作用。
  - **和本章的關聯**：本章硬化參數的出處；注意它也明說 `no_network` 不擋本機檔。

- **[OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)**
  - **讀哪裡**：各語言（Java、.NET、PHP、Python）關閉 DTD／外部實體的具體設定對照表。
  - **和本章的關聯**：把本章 Python 的修補推廣到你實際用的語言；偵測小節的 semgrep 規則可照這裡的樣態寫。

### 部落格 / 研究

- **[What is XXE（PortSwigger Web Security Academy）](https://portswigger.net/web-security/xxe)**
  - **這篇說什麼**：從攻擊面系統講 XXE 的各種型態（檔案讀取、SSRF、blind OOB）。
  - **讀哪裡**：先讀「What is XXE」與「blind XXE」兩節建立全貌；本課只取它的「樣態」用來寫偵測，實驗請留在自架環境。
  - **為什麼值得讀**：它把本章「外部實體＝讀取器」的後果講到具體，讓你知道偵測規則要擋的到底是什麼。

本章讓你看到「同一份 XML，一個 parser 當資料、一個當程式」。但 XML 還有一個更細緻的歧義，專門搞垮數位簽章——「同樣語意、不同位元組」的文件該怎麼算出同一份雜湊？下一章進入 canonicalization（C14N），它是 Part 4 後半每一個簽章洞的前提。

→ [Ch 22 XML canonicalization（C14N）與簽章](./22-xml-canonicalization.md)
