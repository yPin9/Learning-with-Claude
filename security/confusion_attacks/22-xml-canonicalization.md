# Ch 22 — XML canonicalization（C14N）與簽章

> **目標**：搞懂一個看似無聊、卻是 Part 4 後半每一個簽章洞地基的問題——「兩份語意相同、位元組不同的 XML，要怎麼算出同一份雜湊？」答案是 canonicalization（C14N，正規化）。用 lxml 的 c14n 實測兩份位元組不同的文件正規化後變成同一份，再看「C14N 版本／參數不同」怎麼讓同一份文件算出不同 bytes。全章收在：驗章前後比對 canonical bytes、固定 C14N 版本、讓驗章與取值用同一份正規化結果。

> **環境**：WSL2 Ubuntu（Python 3.10.12）、`lxml` 6.2.1（libxml2 2.14.6）、stdlib `xml.etree.ElementTree`（含 C14N 1.1 的 `canonicalize`）。輸出皆實測。

## 為什麼需要這個？

數位簽章（digital signature）的數學很硬：給定一段 bytes，簽章能證明「這段 bytes 沒被改過、且來自持私鑰的人」。但「這段 bytes」四個字藏了一個對 XML 致命的假設——**簽的到底是哪段 bytes？**

對一個檔案、一段 JSON，答案很明確：就是那串位元組，一個 byte 不差。但 XML 不是這樣用的。XML 在傳輸、解析、重新序列化的過程中，位元組會「合法地」改變：屬性順序可以換、`<r></r>` 可以寫成 `<r/>`、單引號可以變雙引號、多餘的命名空間宣告可以增刪、空白可以折疊。這些改動**不改變文件的語意**，XML 規格明說它們等價。於是問題來了：

```text
   簽章方算的 bytes:  <r a="1" b="2"/>
   驗章方收到的 bytes: <r b="2"   a="1"></r>   ← 經過某個 proxy/library 重新序列化
   語意完全相同，但位元組不同 → 雜湊不同 → 簽章「驗不過」
```

如果簽章對「原始 bytes」運算，那麼任何中間環節的合法改寫都會讓簽章失效——XML 簽章根本沒法用。所以 XML-DSig（XML 數位簽章）規格引入了 canonicalization：**在算雜湊之前，先把 XML 轉換成一個「標準形式」（canonical form），讓所有語意等價的寫法都收斂到同一串 bytes。** 簽章方和驗章方都先 C14N、再算雜湊，於是合法改寫不影響結果。

但這個解法本身又開了一道歧義縫：**如果簽章方和驗章方做的 C14N 不是同一套呢？** 不同的 C14N 版本、不同的參數（要不要保留註解？要不要繼承命名空間？），會把同一份文件算成不同的 canonical bytes。這道縫就是 [Ch 23](./23-xml-signature-wrapping.md) 的 XSW 與 [Ch 24](./24-saml-parser-differential.md) 的 SAML 繞過之所以可能的前提。這一章把這道縫看清楚。

## 先建立直覺

把 C14N 想成「在比對兩份合約之前，先請雙方用同一套格式重打一遍」。原本一份用 Word、一份用記事本、字體行距全不同，沒法逐字元比。先各自「重排成標準格式」（同樣字體、同樣縮排、附件按字母排序），再比——這時位元組一致才有意義。

```text
   語意相同、寫法不同的兩份 XML
        A: <r b="2"   a="1">…</r>        B: <r a='1' b='2'>…</r>
             │                               │
             ▼   C14N：套同一套「標準格式」    ▼
        <r a="1" b="2">…</r>            <r a="1" b="2">…</r>
             └───────────── 位元組相同 ──────────────┘
                        ↓
                  算雜湊 → 簽章 / 驗章

   但若兩邊套的「標準格式」不是同一套（版本/參數不同）：
        A 用 C14N 1.0 → bytesX
        B 用 C14N 1.1 → bytesY   ← 又分歧了，簽章的地基本身裂開
```

> 簽章與雜湊的數學本身不在本課範圍；若你對「為什麼雜湊能證明未竄改」還不踏實，先看 [`cryptography`](../cryptography/README.md) 的 [Ch 24 數位簽章與 PKI](../cryptography/24-digital-signatures-pki.md) 與 [Ch 13 雜湊函數](../cryptography/13-hash-functions.md)。本章只處理「簽的是哪段 bytes」這個 XML 專屬問題。

## 核心概念：C14N 把等價寫法收斂成一份 bytes

C14N 規格規定了一串「標準化」動作。最重要的幾條：

- **屬性排序**：屬性按（命名空間, 名稱）排序，消除順序差異。
- **引號統一**：屬性值一律用雙引號。
- **空標籤展開**：`<r/>` 一律寫成 `<r></r>`。
- **空白處理**：標籤之間、屬性之間的多餘空白按規則處理（注意：元素**內容**裡的空白通常保留，因為那是資料）。
- **命名空間宣告正規化**：宣告放到需要它的元素上、按規則排序。
- **編碼統一**：輸出一律 UTF-8。

直接看 lxml 把兩份位元組不同的文件收斂成同一份：

```python
# ch22_c14n.py（節錄）
import lxml.etree as LET, io
def c14n(data, **kw):
    out = io.BytesIO()
    LET.fromstring(data).getroottree().write_c14n(out, **kw)
    return out.getvalue()

docA = b'<r b="2"   a="1">  <c>x</c></r>'
docB = b"<r a='1' b='2'>  <c>x</c></r>"
print("A:", docA, "\nB:", docB, "\n原始相等?", docA == docB)
ca, cb = c14n(docA), c14n(docB)
print("C14N A:", ca, "\nC14N B:", cb, "\n正規化後相等?", ca == cb)
```

真實輸出：

```text
A: b'<r b="2"   a="1">  <c>x</c></r>'
B: b"<r a='1' b='2'>  <c>x</c></r>"
原始相等? False

C14N A: b'<r a="1" b="2">  <c>x</c></r>'
C14N B: b'<r a="1" b="2">  <c>x</c></r>'
正規化後相等? True
```

逐行讀懂這個收斂：

- 原始 A、B 位元組不同（屬性順序 `b,a` vs `a,b`、引號雙 vs 單、屬性間空白多寡不同）。
- C14N 後：屬性都排成 `a="1" b="2"`、引號都變雙引號、屬性間多餘空白消失。**兩份變成一模一樣的 bytes。**
- 但注意 `<c>` 前面那**兩個空白被保留了**——因為那是元素內容（資料），不是標記間的格式空白。這條界線很重要：C14N 不是「把所有空白清光」，它精準地只動「不影響語意的格式空白」。

這就是 XML 簽章能運作的基礎：A 方簽的是 `<r a="1" b="2">  <c>x</c></r>`，B 方收到 B 那種寫法，先 C14N 也得到同一串，雜湊相同，驗章通過。合法改寫被 C14N 吸收掉了。

## 底層機制：同一份文件，C14N 參數不同 → bytes 不同

C14N 能運作的前提是「雙方用同一套 C14N」。現在看它的黑暗面：同一份文件，C14N 的**版本與參數**不同，算出的 bytes 就不同。兩個最常見的分歧點：註解、命名空間繼承。

### 分歧點一：註解要不要保留

```python
doc_cmt = b'<r><!-- secret --><c>x</c></r>'
print("with_comments=False:", c14n(doc_cmt, with_comments=False))
print("with_comments=True :", c14n(doc_cmt, with_comments=True))
```

真實輸出：

```text
with_comments=False: b'<r><c>x</c></r>'
with_comments=True : b'<r><!-- secret --><c>x</c></r>'
```

同一份含註解的文件，`with_comments=False`（這是 C14N 的預設、也是 SAML 常用的）把註解整個丟掉；`with_comments=True`（對應 "C14N with comments" 這個獨立演算法識別碼）保留。於是：

- 若**簽章方**用「不含註解」的 C14N 算雜湊，簽的是 `<r><c>x</c></r>`。
- 攻擊者在文件裡塞一個註解 `<!-- ... -->`。
- 若**驗章庫**也用「不含註解」正規化，註解被丟掉，雜湊仍相符——簽章「驗過」了，即使文件被動過（加了註解）。

這個「註解被 C14N 吃掉、所以驗章對它視而不見」的性質，看起來無害（註解本來就不是資料）。但如果**業務取值的 parser** 處理註解的方式和 C14N 不同——例如它把 `trusted<!---->evil` 的註解當分隔、合併前後文字——那麼「驗章看到的值」和「業務用到的值」就分岔了。這正是 [Ch 24](./24-saml-parser-differential.md) SAML 繞過的核心機制，根就埋在這一行輸出裡。

### 分歧點二：inclusive vs exclusive C14N（命名空間繼承）

這是 C14N 最惡名昭彰的分歧。XML 有兩套主要的 C14N：

- **inclusive C14N（C14N 1.0 / 1.1）**：正規化一個元素時，把它**從祖先繼承來的**所有命名空間宣告都「拉下來」寫在這個元素上，即使它根本沒用到。
- **exclusive C14N**：只保留這個元素**實際用到**的命名空間宣告，不相關的祖先宣告不拉下來。

```python
ns = b'<a:r xmlns:a="urn:x" xmlns:unused="urn:y"><a:c>x</a:c></a:r>'
print("inclusive :", c14n(ns, exclusive=False))
print("exclusive :", c14n(ns, exclusive=True))
```

真實輸出：

```text
inclusive (c14n 1.0): b'<a:r xmlns:a="urn:x" xmlns:unused="urn:y"><a:c>x</a:c></a:r>'
exclusive (c14n excl): b'<a:r xmlns:a="urn:x"><a:c>x</a:c></a:r>'
```

同一份文件：inclusive 保留了那個根本沒用到的 `xmlns:unused="urn:y"`，exclusive 把它刪掉。兩份 canonical bytes 不同 → 雜湊不同。

為什麼這會變成漏洞的地基？因為 XML 簽章裡，「被簽的那段子樹」常常是從一個更大的文件裡**抽出來**單獨 C14N 的。用 inclusive，抽出來的子樹會把它原本所在位置的祖先命名空間「背」在身上；一旦這段子樹被搬到文件的**另一個位置**（XSW 攻擊幹的事，見 [Ch 23](./23-xml-signature-wrapping.md)），它背的祖先命名空間可能變了，canonical bytes 就變了，簽章就壞了——**這反而是防禦**。exclusive C14N 設計出來就是為了讓子樹「搬家」後 canonical 結果不變，方便合法的簽章重組；但這個「搬家不影響簽章」的性質，也正是攻擊者想要的——它讓移動節點不破壞簽章。**C14N 版本的選擇，直接決定了 XSW 好不好打。**

### stdlib ET 的 canonicalize 是另一套實作

Python 3.8+ 的 `xml.etree.ElementTree.canonicalize` 實作的是 C14N 1.1：

```python
import xml.etree.ElementTree as ET
print(ET.canonicalize(docA.decode()))   # <r a="1" b="2">  <c>x</c></r>
print(ET.canonicalize(docA.decode()) == ET.canonicalize(docB.decode()))  # True
```

真實輸出（A、B 正規化後）：

```text
A: <r a="1" b="2">  <c>x</c></r>
B: <r a="1" b="2">  <c>x</c></r>
   相等? True
```

在這個簡單例子上，ET 的 C14N 1.1 和 lxml 的 C14N 1.0 給出相同結果。但**別把這個巧合當成保證**——在含註解、含未用命名空間、含 xml:base／xml:lang 屬性繼承的文件上，1.0 和 1.1 的規則有實質差異（1.1 改了 xml:* 屬性的繼承處理）。「兩個實作在我的簡單測資上一致」不等於「它們是同一套 C14N」。這正是你在簽章系統裡最該用差分測試盯住的地方。

### 分歧點三：子樹抽取——inclusive 背祖先、exclusive 不背

前兩個分歧點是「同一份整文件，參數不同」。但 C14N 的真正戰場是**子樹**：被簽的幾乎永遠是文件裡的一塊（一個 Assertion、一個 SOAP body），不是整份。一旦你把一塊子樹抽出來單獨 C14N，「它從祖先繼承來的命名空間要不要跟著下來」就成了 inclusive 與 exclusive 的分水嶺。直接把 `<a:item>` 從它所在的文件抽出來正規化：

> **新增範例的環境**：以下幾段新程式在本機實測——Python 3.13.12、lxml 6.2.1（libxml2 2.11.9）、PyYAML 6.0.5、defusedxml 0.7.1；與章首 WSL 環境的 libxml2／PyYAML 小版本不同，輸出已逐一在本機重跑。章首既有的輸出不動。

```python
# ch22_subtree.py（節錄）
import lxml.etree as LET
def sub(el, exclusive):               # 對「單一子樹」做 C14N
    return LET.tostring(el, method="c14n", exclusive=exclusive)

doc = b'<env xmlns:a="urn:x" xmlns:soap="urn:soap"><body><a:item>x</a:item></body></env>'
item = LET.fromstring(doc).find('.//{urn:x}item')
print("inclusive 子樹:", sub(item, False))
print("exclusive 子樹:", sub(item, True))
```

真實輸出：

```text
inclusive 子樹: b'<a:item xmlns:a="urn:x" xmlns:soap="urn:soap">x</a:item>'
exclusive 子樹: b'<a:item xmlns:a="urn:x">x</a:item>'
```

`<a:item>` 自己只用到前綴 `a`，根本沒碰 `soap`。但 **inclusive 把祖先的 `xmlns:soap="urn:soap"` 也「背」了下來**寫在子樹上；exclusive 只留 `a`，把不相關的 `soap` 丟掉。這兩份 canonical bytes 不同——而這正是「搬家會不會破壞簽章」的機制起點。把同一個 `<a:item>` 放進兩個祖先命名空間不同的文件，再看兩種 C14N 的反應：

```python
# ch22_subtree.py（節錄）
homeA = b'<env  xmlns:a="urn:x" xmlns:soap="urn:soap"><body><a:item>x</a:item></body></env>'
homeB = b'<wrap xmlns:a="urn:x" xmlns:extra="urn:z"><a:item>x</a:item></wrap>'
iA = LET.fromstring(homeA).find('.//{urn:x}item')
iB = LET.fromstring(homeB).find('{urn:x}item')
print("inclusive  @A:", sub(iA, False))
print("inclusive  @B:", sub(iB, False))
print("inclusive 搬家後相等?", sub(iA, False) == sub(iB, False))
print("exclusive 搬家後相等?", sub(iA, True)  == sub(iB, True))
```

真實輸出：

```text
inclusive  @A: b'<a:item xmlns:a="urn:x" xmlns:soap="urn:soap">x</a:item>'
inclusive  @B: b'<a:item xmlns:a="urn:x" xmlns:extra="urn:z">x</a:item>'
inclusive 搬家後相等? False
exclusive 搬家後相等? True
```

這四行把分歧點二那段抽象的話釘成了實證：

- **inclusive**：`@A` 背了 `soap`、`@B` 背了 `extra`，canonical bytes 不同 → 同一塊內容搬到不同位置，雜湊就變、簽章就壞。對攻擊者這是**阻力**。
- **exclusive**：`@A`、`@B` 完全一致——子樹搬到哪裡，canonical 結果都不變、簽章都還成立。這對合法的訊息重組（中介在外層加 header）是**便利**，對移動節點的 XSW（[Ch 23](./23-xml-signature-wrapping.md)）也同樣是便利。

這就是為什麼「用 exclusive C14N 的系統，XSW 更好打」不是一句口號，而是上面 `exclusive 搬家後相等? True` 這一行的直接後果：攻擊者把被簽子樹原封不動搬到一個取值邏輯走不到的角落，簽章照樣有效，而文件的「有效內容」已經換人。練習 3 要你親手重現的，就是這條。

## 對比與取捨

| C14N 變體 | 註解 | 未用命名空間 | 子樹搬家後 canonical | 典型用途 |
|---|---|---|---|---|
| C14N 1.0 inclusive | 預設丟 | 繼承保留 | 會變（搬家破壞簽章） | 整份文件簽章 |
| C14N 1.1 inclusive | 預設丟 | 繼承保留 | 會變 | 修正了 1.0 的 xml:* 繼承 |
| Exclusive C14N | 預設丟 | 只留用到的 | 不變（搬家不破壞簽章） | 子樹可重組的場景（SOAP、SAML） |
| 任一變體 + with comments | 保留 | 同上 | 同上 | 需要對註解也簽章時（罕見） |

讀這張表的重點：**「要簽的子樹會不會被重組」決定你該用哪套 C14N，而這個選擇直接影響攻擊面。** Exclusive 的「搬家不變」是把雙面刃——它讓合法的訊息重組（中介加 header）不破壞簽章，但也讓攻擊者移動節點（XSW）不破壞簽章。沒有「絕對安全的 C14N」，只有「和你的威脅模型對不對得上的 C14N」。

## 踩雷集錦

1. **錯誤直覺：「簽章對 bytes 運算，所以文件改了簽章一定失效。」** 對一般檔案是，對 XML 不是。C14N 刻意讓一大類改動（屬性順序、引號、空標籤、未用命名空間）**不影響**雜湊——這是設計，不是 bug。你要時刻知道「哪些改動會被 C14N 吸收掉」，那些就是攻擊者可以免費改的部分。
2. **錯誤直覺：「兩個 C14N 實作在我的測資上一致，就是同一套。」** 簡單測資會矇混過去；分歧藏在註解、未用命名空間、xml:* 屬性繼承這些邊角。要用一組**刻意踩這些邊角**的測資做差分（練習 D）。
3. **邊界情況：C14N 不清元素內容裡的空白。** 它只動格式空白。所以 `<c>  x  </c>` 裡的空白是資料、會被簽；別以為 C14N 會幫你 trim。
4. **安全問題：驗章用的 canonical 結果和取值用的不是同一份。** 驗章庫 C14N 出一份、算雜湊、驗過；業務邏輯再用另一個 parser 重新讀原始文件取值。兩者對註解／命名空間的處理若不同，驗的和用的就不是同一個東西——[Ch 23](./23-xml-signature-wrapping.md)、[Ch 24](./24-saml-parser-differential.md) 的洞全長在這裡。
5. **效能／正確性陷阱：exclusive C14N 的 InclusiveNamespaces PrefixList。** exclusive 允許指定「有哪些前綴仍要當 inclusive 處理」，這個清單設錯會讓合法簽章忽好忽壞，也會改變攻擊面。設定它時要清楚每個前綴為什麼在清單裡。
6. **錯誤直覺：「用 inclusive 比較保險，因為它多保留東西。」** 方向反了。inclusive 的「多背祖先命名空間」讓子樹搬家會破壞簽章——這對防禦其實是好事（見上面實測）。真正危險的是 exclusive 的「搬家不變」。這裡「保留得多」不等於「比較安全」，要看的是「哪種選擇讓你的威脅模型下的非法重組會破壞簽章」。
7. **邊界情況：C14N 只保證位元組等價，不保證『值』等價。** 兩份文件 C14N 後 bytes 相同，代表 XML 結構等價；但「取值 parser 讀出來的字串」是另一回事——C14N 吃掉的註解，到了把註解當分隔的取值 parser 那裡又復活成分歧。別把「C14N 相等」誤當成「下游一定讀到同一個值」，那是 [Ch 24](./24-saml-parser-differential.md) 整章的反例。

## 進階：再往深一層

C14N 真正的深水區是它和 XML-DSig 的 `<Reference>`／`<Transforms>` 的互動。一份 XML 簽章不是「對整份文件算一個雜湊」，而是：每個 `<Reference>` 用一個 URI 指向「要簽的那塊」，再經過一串 `<Transforms>`（可能包含一次 C14N、一次 XPath 篩選、一次 enveloped-signature 轉換……）處理後才算 `<DigestValue>`。

```text
   <Reference URI="#_signed">
     <Transforms>
       <Transform Algorithm="...enveloped-signature"/>  ← 把 Signature 自己從被簽內容挖掉
       <Transform Algorithm="...xml-exc-c14n#"/>         ← exclusive C14N
     </Transforms>
     <DigestMethod .../> <DigestValue>...</DigestValue>
   </Reference>
```

這串 transform 的每一步都是歧義來源：`URI="#_signed"` 怎麼解析成「哪個節點」（ID 屬性怎麼認？）、enveloped transform 怎麼決定「哪個 Signature 要挖掉」、C14N 用哪個版本——任何一步讓「驗章庫算雜湊時處理的節點」和「應用程式最後信任的節點」不一致，簽章就被繞過。**C14N 只是這條 transform 鏈裡最基礎的一環，但它定義了「位元組等價」這個整條鏈都依賴的概念。** 下一章的 XSW 就是在玩 `URI="#..."` 到「哪個節點」的解析歧義。

> 橫向對照：這條「驗的節點 ≠ 用的節點」的歧義，和 [Ch 3](./03-parser-differential-theory.md) 的「分歧有方向性」是同一回事——要讓**驗章側**看到安全值、**取值側**看到危險值。C14N 決定了哪些改動對驗章側是隱形的。

## 動手練習

1. **找出 C14N 吃掉的改動。** 拿 `<r a="1" b="2"/>`，分別做「換屬性順序」「加一個未用命名空間」「`<r/>` 展開成 `<r></r>`」「在中間加註解」四種改動，各自 C14N 後和原版比 bytes。列出哪些改動被吸收（bytes 不變）、哪些沒有。被吸收的那些，就是攻擊者能免費改的。
2. **1.0 vs 1.1 的真分歧。** 造一份帶 `xml:lang` 繼承的文件（祖先有 `xml:lang="en"`，抽出不含該屬性的子樹），分別用 lxml 的 C14N 1.0（`write_c14n`）和 ET 的 C14N 1.1（`canonicalize`）正規化，看它們對 `xml:lang` 的繼承處理是否不同。這是「兩個實作不是同一套」的實證。
3. **inclusive vs exclusive 對搬家的反應。** 把 `ch22_c14n.py` 的 `ns` 文件裡的 `<a:c>` 子樹「搬」到另一個命名空間環境下（包一層新的祖先宣告），分別用 inclusive 和 exclusive C14N，確認 exclusive 的結果不變、inclusive 的變。這解釋了為什麼 exclusive 讓 XSW 更好打。

## 偵測與修補

**偵測（把 canonical bytes 變成可觀測的訊號）**：

- **驗章前後比對 canonical bytes**：在驗章流程裡，把「驗章庫實際算雜湊所用的那段 canonical bytes」記錄下來（多數庫可開 debug／hook 取得），再把「業務邏輯最後取值所根據的那段」也 C14N 一次，兩者比對。不一致就是警報——代表你驗的和用的不是同一個東西。
- **差分測試 C14N 實作**：用一組刻意踩邊角（註解、未用命名空間、xml:* 繼承、空標籤）的測資，餵給你系統裡所有會做 C14N 的元件（驗章庫、記錄庫、WAF），比對輸出。任何分歧都要解釋清楚。練習 D 的 round-trip 差分器可以擴充成這個。
- **掃 C14N 演算法識別碼**：在簽章文件與設定裡 grep `Algorithm="..."`，確認用的是哪個 C14N（inclusive/exclusive、with/without comments）。把「允許的演算法清單」寫死，拒絕清單外的——攻擊者有時靠「宣告一個你沒料到的 transform」來改變 canonical 結果。這段把「允許清單」做成可跑的閘：

```python
# ch22_scan_alg.py（節錄）— 掃 SignedInfo／Transforms 裡的 C14N 識別碼
import lxml.etree as LET
ALLOWED = {'http://www.w3.org/2001/10/xml-exc-c14n#'}   # 只允許 exclusive、無註解
ns = {'d': 'http://www.w3.org/2000/09/xmldsig#'}
def scan(sig_bytes):
    r = LET.fromstring(sig_bytes)
    algs = r.xpath('//d:CanonicalizationMethod/@Algorithm | //d:Transform/@Algorithm',
                   namespaces=ns)
    for a in algs:
        bad = ('WithComments' in a) or ('c14n' in a.lower() and a not in ALLOWED)
        print(("[警報] " if bad else "[OK]   ") + a)
```

對一份宣告了 `...xml-c14n-20010315#WithComments`（保留註解的 C14N）的 `<Signature>`，真實輸出：

```text
[OK]   http://www.w3.org/2001/10/xml-exc-c14n#
[OK]   http://www.w3.org/2000/09/xmldsig#enveloped-signature
[警報] http://www.w3.org/TR/2001/REC-xml-c14n-20010315#WithComments
```

「WithComments」被標紅——因為「保留註解的 C14N」讓註解進入被簽內容，一旦取值 parser 對註解的處理和它不同，就開出 [Ch 24](./24-saml-parser-differential.md) 的縫。enveloped-signature 不是 C14N、故放行。重點不是這幾行字串，而是**把「我這套系統到底允許哪些 canonical 演算法」從隱性約定變成一道會報警的檢查**。

**修補（讓簽章的地基不裂）**：

- **固定 C14N 版本**：整個系統（簽章端、驗章端、任何中介）明確用**同一個** C14N 演算法識別碼，寫進設定、禁止協商。不要讓文件自己宣告它想用哪個 transform。
- **驗章用的 = 取值用的**：驗章成功後，**從被驗章的那段 canonical 結果（或被驗章節點）直接取值**，不要回頭重新解析原始文件。這一條是 Part 4 所有簽章洞的通用解藥，[Ch 23](./23-xml-signature-wrapping.md)、[Ch 24](./24-saml-parser-differential.md) 會反覆回到它。
- **收斂輸入**：在驗章前，先把文件用你指定的 C14N 正規化成一份乾淨 bytes，之後全流程只碰這份——消除「原始文件還在、被別處重新解析」的機會。
- **用成熟函式庫、別自組**：C14N + XML-DSig 的 transform 鏈極難寫對，自己拼 lxml + 手算雜湊幾乎一定出洞。用 `xmlsec`（libxmlsec 綁定）這種把 C14N／transform／驗章綁成一體的庫，讓「驗的節點」和「取值節點」天生一致——這是 [Ch 23](./23-xml-signature-wrapping.md) 修補的核心。

## 本章重點整理

- 數位簽章對 bytes 運算，但 XML 的 bytes 會合法地改變（屬性順序、引號、空標籤、未用命名空間……）。C14N 把所有語意等價寫法收斂成同一份 canonical bytes，讓簽章可用。
- 實測：`<r b="2" a="1"/>` 和 `<r a='1' b='2'></r>` 位元組不同，C14N 後變成同一串；但元素內容裡的空白被保留（那是資料）。
- C14N 的黑暗面：同一份文件，版本／參數不同 → canonical bytes 不同。兩個最常見分歧點是「註解保不保留」與「inclusive vs exclusive 命名空間繼承」。
- exclusive C14N 的「子樹搬家不變」是雙面刃：方便合法重組，也讓 XSW 移動節點不破壞簽章。實測：同一個 `<a:item>` 搬到不同祖先環境，inclusive 的 canonical bytes 變、exclusive 不變。
- 「C14N 吃掉的改動」就是攻擊者能免費改的部分；「驗章用的 canonical ≠ 取值用的」是後兩章所有洞的根。
- 修補核心：固定 C14N 版本、驗章用的即取值用的、用成熟函式庫別自組。

## 自我檢核

- [ ] 能解釋為什麼 XML 簽章需要 C14N，而一般檔案簽章不需要。
- [ ] 能說出至少四種「被 C14N 吸收掉、不影響雜湊」的改動。
- [ ] 能解釋 inclusive 與 exclusive C14N 的差別，以及它為什麼影響 XSW 的難度。
- [ ] 能用「子樹抽取時祖先命名空間背不背下來」說明 inclusive／exclusive 對搬家的不同反應。
- [ ] 能說明「註解被 C14N 丟掉」如何和「取值 parser 把註解當分隔」疊加成繞過。
- [ ] 能設計一個差分測試，驗證系統裡兩個 C14N 實作是不是同一套。
- [ ] 能說出「驗章用的 = 取值用的」為什麼是通用解藥。

## 延伸閱讀

### 官方文件 / Spec

- **[Canonical XML 1.1（W3C Recommendation）](https://www.w3.org/TR/xml-c14n11/)**
  - **讀哪裡**：Section 2「Terminology」與 2.x 的正規化規則清單——屬性排序、命名空間處理、空白那幾條就是本章實測的規格依據。
  - **和本章的關聯**：ET 的 `canonicalize` 實作的就是這份；對照 lxml 的 1.0 即見版本差異。

- **[Exclusive XML Canonicalization（W3C）](https://www.w3.org/TR/xml-exc-c14n/)**
  - **讀哪裡**：開頭的 motivation——它白紙黑字說明「為什麼需要『子樹搬家 canonical 不變』」，正是 XSW 既靠它又怕它的那個性質。
  - **和本章的關聯**：本章 inclusive vs exclusive 實測的規格出處。

- **[XML Signature Syntax and Processing（XML-DSig）](https://www.w3.org/TR/xmldsig-core/)**
  - **讀哪裡**：`<Reference>`／`<Transforms>` 那節——進階小節那條 transform 鏈的定義在這裡。
  - **注意**：整份很長，先只讀 Reference 與 Transform 兩節，其餘留到 [Ch 23](./23-xml-signature-wrapping.md)。

### 函式庫 / 工具

- **[xmlsec（PyPI，libxmlsec1 的 Python 綁定）](https://pypi.org/project/xmlsec/)**
  - **讀哪裡**：README 的 `sign`／`verify` 範例，看它如何把 C14N、transform、雜湊、驗章綁成**一個**呼叫——你不用自己拼 lxml + 手算雜湊。
  - **前提**：本章的 C14N 概念；配合 [Ch 23](./23-xml-signature-wrapping.md) 修補小節「用成熟函式庫」一起看。
  - **和本章的關聯**：它是「固定 C14N 版本、驗的即用的」在 Python 生態的具體落地；自組 lxml 流程最容易在 transform 鏈某一步漏掉一致性，這個庫把那條鏈替你收斂。

### 部落格 / 研究

- **[On Breaking SAML: Be Whoever You Want to Be](https://www.usenix.org/system/files/conference/usenixsecurity12/sec12-final91.pdf)** — Somorovsky 等（USENIX Security 2012）
  - **這篇說什麼**：XSW 的奠基論文，但它對 C14N 與「被簽節點 vs 被用節點」的分析，正是本章「驗的 ≠ 用的」的理論源頭。
  - **讀哪裡**：Section 3（attack model）先看；C14N 相關的討論散在 countermeasure 一節。
  - **為什麼值得讀**：它讓你看到本章這個「無聊」的正規化問題如何直接長成完整的身分偽冒——[Ch 23](./23-xml-signature-wrapping.md) 的主素材。

本章把「位元組等價」這個簽章地基講清楚了。但簽章驗的是「某一段子樹」，應用信任的是「某一段子樹」——如果這兩段**不是同一段**呢？下一章進入 XML signature wrapping，看攻擊者怎麼讓「驗章 parser 看到的節點」和「業務取值 parser 看到的節點」分岔。

→ [Ch 23 XML signature wrapping（XSW）](./23-xml-signature-wrapping.md)
