# Ch 24 — SAML 實戰：parser differential 繞過驗證

> **目標**：以公開案例做 post-mortem（事後根因分析）——兩個 XML parser 對**同一個節點的文字內容**讀出不同的值，怎麼在簽章完全有效的前提下繞過 SAML 驗證。用 lxml 與 stdlib ElementTree 對同一份 NameID 取文字，親眼看它們拿到不同身分，再看 parse→serialize round-trip 的位元組分歧。全章走「根因 → 官方 patch → 偵測 → 修補」，用 python round-trip 差分**示意**（不是可運作繞過）。收在：把 round-trip 一致性測試放進 CI、用 OIDC 取代 SAML、少用自組 XML、釘死函式庫版本。

> **環境**：WSL2 Ubuntu（Python 3.10.12）、`lxml` 6.2.1（libxml2 2.14.6）、stdlib `xml.etree.ElementTree`。NameID 取值與 round-trip 分歧皆實測；Go `encoding/xml` 一側標「未實測，理論預期」，依公開揭露說明。

## 為什麼需要這個？

[Ch 23](./23-xml-signature-wrapping.md) 的 XSW 是「驗章看 A 節點、取值看 B 節點」——錯位發生在**節點層**。這一章的分歧更細、也更陰險：驗章和取值看的是**同一個節點**，但兩個 parser 對「這個節點的文字內容是什麼」讀出不同的字串。錯位發生在**文字層**。

這類洞是整個 Part 4 理論最乾淨的收束，因為它把前三章的每一塊都用上了：[Ch 21](./21-xml-parsing-abyss.md) 的註解／CDATA 處理差異、[Ch 22](./22-xml-canonicalization.md) 的「C14N 把註解吃掉」、[Ch 23](./23-xml-signature-wrapping.md) 的「驗的 ≠ 用的」——它們在一個真實的、反覆在各家 SAML 實作上復發的 bug 裡合流。搞懂這一章，你就握有一把能套到任何「多 parser 處理同一份簽章文件」系統的診斷工具。

本章用 post-mortem 的方式講：先看公開案例的根因，再看官方怎麼 patch，最後落到你自己系統的偵測與修補。所有動手都是本機示意，不產出任何可送進真實 IdP／SP 的訊息。

## 先建立直覺

延續 [Ch 23](./23-xml-signature-wrapping.md) 的文件夾比喻。這次攻擊者不新增夾子、不動封條，他**在夾子裡那行名字中間，插了一個肉眼看不見的記號**：

```text
   NameID 的內容：admin@trusted.com<!---->.evil.com
                   └─ 一個 XML 註解，照理「不是資料」 ─┘

   驗章庫 / parser A：「文字到註解就斷了」 → 讀到 admin@trusted.com
   取值邏輯 / parser B：「註解丟掉、前後文字接起來」 → 讀到 admin@trusted.com.evil.com

   同一個節點、同一份 bytes，兩個 parser 讀出兩個身分
```

一個把 `admin@trusted.com`（去掉註解後的前半）當成「被簽、可信的使用者」，另一個把 `admin@trusted.com.evil.com`（註解兩側拼起來）當成「要登入的使用者」——或者反過來。攻擊者只要讓「驗章／比對那一側」讀到可信值、「發身分那一側」讀到他要的值，就登入成了別人，而簽章從頭到尾有效。

> 這正是 [Ch 22](./22-xml-canonicalization.md) 那行輸出的後果：C14N 預設把註解吃掉，所以**驗章對註解視而不見**（加了註解雜湊還是相符、簽章還是有效）；而取值 parser 若把註解當分隔，就和驗章看到了不同的字串。兩章在這裡合流。

## 核心案例：NameID 註解截斷（CVE-2017-11427 一族）

2018 年 Duo Labs 揭露了一系列 SAML 實作的漏洞（涵蓋 OneLogin、python3-saml、OmniAuth-SAML、Clef 等多個函式庫，對應 CVE-2017-11427、CVE-2017-11428 等）。根因就是「XML 註解讓不同的文字抽取方式產生分歧」。我們用兩個 Python parser 把這個根因**實測**出來：

```python
# ch24_roundtrip.py（節錄）
import lxml.etree as LET
import xml.etree.ElementTree as ET

frag = '<NameID>admin@trusted.com<!---->.attacker.com</NameID>'

el = LET.fromstring(frag)
print("lxml  .text               ->", repr(el.text))
print("lxml  ''.join(itertext()) ->", repr(''.join(el.itertext())))
el2 = ET.fromstring(frag)
print("ET    .text               ->", repr(el2.text))
print("ET    ''.join(itertext()) ->", repr(''.join(el2.itertext())))
```

真實輸出：

```text
lxml  .text               -> 'admin@trusted.com'
lxml  ''.join(itertext()) -> 'admin@trusted.com.attacker.com'
ET    .text               -> 'admin@trusted.com.attacker.com'
ET    ''.join(itertext()) -> 'admin@trusted.com.attacker.com'
```

這四行是整個 CVE 家族的根因，逐行讀懂：

- **`lxml .text`** → `'admin@trusted.com'`。lxml 的 `.text` 只回傳「元素開頭到第一個子節點（這裡是註解節點）之前」的文字，註解之後的 `.attacker.com` 變成註解節點的 `tail`，不在 `.text` 裡。所以 lxml 用 `.text` 的話，只看到註解前半段。
- **`ET .text`** → `'admin@trusted.com.attacker.com'`。stdlib ET 的 expat **預設把註解整個丟棄**，於是前後兩段文字變成相鄰、合併成一個文字節點，`.text` 直接是全部。
- **同一個 NameID、同一份 bytes，lxml 的 `.text` 和 ET 的 `.text` 讀出兩個不同的使用者名稱。** 這就是分歧——不在節點層（都是那個 NameID），在文字層。

把它接回攻擊：假設一個 SAML 實作**驗章／比對白名單時**用「某種只取第一段文字」的方式（讀到 `admin@trusted.com`，在白名單內，放行），**建立登入 session 時**用「取完整文字內容」的方式（讀到 `admin@trusted.com.attacker.com`，或反過來讓截斷後剛好等於某個目標帳號）。不同的實作組合讓攻擊者能把簽給 A 帳號的 Assertion 挪用成登入 B 帳號。影響等級：**身分偽冒／認證繞過**。利用細節請見 Duo 的原文，本課到根因為止。

## 底層機制：round-trip 分歧——parse 後再序列化，bytes 就變了

註解截斷是「取文字」層的分歧。更一般的 parser differential 是 **round-trip 分歧**：一份 XML 被 parser parse 成樹、再 serialize 回 bytes，不同 parser 吐出的 bytes 不同。當一個系統裡「驗章的元件」和「轉送／儲存／再解析的元件」用不同 parser，round-trip 分歧就讓「被簽的 bytes」和「下游實際處理的 bytes」分家。

```python
# ch24_roundtrip.py（節錄）
src = '<a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>'
print("lxml :", LET.tostring(LET.fromstring(src)).decode())
print("ET   :", ET.tostring(ET.fromstring(src), encoding='unicode'))
```

真實輸出：

```text
原始 : <a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>
lxml : <a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>
ET   : <ns0:r xmlns:ns0="urn:x"><b>1</b><b>2</b></ns0:r>
round-trip 後兩者位元組相等? False
```

同一份輸入，round-trip 後：

- **lxml** 原樣保留——命名空間前綴還是 `a`、註解 `<!--c-->` 還在。
- **ET** 把前綴改寫成 `ns0`、**把註解整個刪掉**。

兩份 bytes 完全不同。若 A 元件（用 lxml）對含註解的版本算雜湊、簽章；B 元件（用 ET）把文件 round-trip 一次再往下送，下游拿到的是沒有註解、前綴被改的版本——canonical 若沒把這些差異全吸收，雜湊就對不上；而若攻擊者精心安排，讓「被簽版本」通過驗章、「round-trip 後版本」承載不同語意，分歧就被利用了。

想真正在腦中畫出分歧發生的那一刻，要下到 parser 的**事件層**。XML parser（expat、libxml2 都是）本質上是邊掃位元組邊發事件：遇到文字發 `characters`、遇到元素發 `startElement`、遇到註解發 `comment`。不同綁定對這些事件的**預設處理**不同，分歧就從這裡長出來：

```text
   輸入:  admin@trusted.com <!----> .attacker.com
   掃描器發出的事件流（概念）:
     characters("admin@trusted.com")   comment("")   characters(".attacker.com")
            │                             │                     │
   lxml：三個事件各建一個節點            → .text 只拿第一個 characters
         （text 節點 + comment 節點 +      註解後的文字成了 comment 節點的 tail
           tail 文字）
   expat/ET：預設「沒註冊 comment 處理器」→ comment 事件被丟棄
         於是前後兩個 characters 事件   → 合併成一段相鄰文字
         中間沒有節點把它們隔開            .text 直接是整串
```

關鍵在那個被丟棄的 `comment` 事件：**lxml 把註解具現成一個真實節點**，於是它像一道牆，把前後文字切成 `.text` 和 `.tail` 兩段；**expat 預設根本不建註解節點**，牆不存在，前後文字就黏成一段。同一串位元組、同一個掃描順序，只因為「註解事件要不要落地成節點」這個預設不同，`.text` 就讀出兩個值。這也解釋了為什麼「過濾註解」治標不治本——它是在事件流之前先改輸入，但只要還有**別的**會建節點的結構（子元素、處理指令），牆就還在，截斷照舊（上面巢狀元素實測即是）。

> **公開案例對照（未實測，理論預期）**：task 提到的 **GitHub Enterprise（2025）libxml2 行為繞過 SAML** 與 **Mattermost 的 Go `encoding/xml` round-trip** 都是這個骨架的實例。Go 的 `encoding/xml` 在命名空間與某些字元的 round-trip 上有長期已知的「不保真」行為（它會重寫前綴、對某些結構的 marshal/unmarshal 不對稱），使得「Go 驗章後 re-marshal 的 XML」和「原始被簽 XML」不是同一份，攻擊者藉此讓驗章庫與取值邏輯看到不同內容。這一側我沒有 Go 環境實測，依公開揭露陳述；但上面 lxml vs ET 的 round-trip 分歧，就是同一個機制在 Python 兩個 parser 上的可跑縮影。

## post-mortem：官方怎麼 patch

這類 bug 的官方修補，幾乎都收斂到同一招——**不要用「可能被註解切斷」的方式取文字**：

```text
   根因：  用 node.text（只取第一段）或某種會被註解影響的抽取方式
   錯誤修法：  「把註解過濾掉再解析」——治標，攻擊者換 CDATA、換實體、換零寬字元
   正確修法：
     1. 取 NameID／屬性值時，用「串接所有文字子節點」的方式（itertext/textContent），
        讓結果不因註解位置而變；或在驗章前先做一次正規化，去除註解節點。
     2. 更根本：驗章後，從「被 C14N 正規化、被驗章擔保的那份內容」取值，
        不要回頭用應用自己的 parser 重讀原始文件。
```

python3-saml 的修補就是改用「對 NameID 做正規化 / 用一致的文字抽取」，OneLogin 的修補類似。**注意「過濾註解」是錯誤修法**：它把一個具體的 payload（註解）擋掉，但沒解決「兩個 parser 對同一節點讀出不同文字」的根因——攻擊者換個 payload（CDATA 邊界、數值字元引用、零寬字元、巢狀元素）就繞回來。我們把這個假修補**實測**打臉：一個「先用正則過濾掉註解、再用 lxml `.text` 取值」的修法，對三種 payload 的反應：

```python
# ch24_fakefix.py（節錄）
def fake_fix(xml): return LET.fromstring(re.sub(r'<!--.*?-->','',xml).encode()).text
def naive(xml):    return LET.fromstring(xml.encode()).text
for name, xml in {
    "註解":   '<NameID>admin@ok.com<!---->.evil.com</NameID>',
    "CDATA":  '<NameID>admin@ok.com<![CDATA[.evil.com]]></NameID>',
    "數值引用":'<NameID>admin@ok.com&#46;evil.com</NameID>'}.items():
    print(name, "未修補:", repr(naive(xml)), " 假修補:", repr(fake_fix(xml)))
```

真實輸出：

```text
註解    未修補: 'admin@ok.com'          假修補: 'admin@ok.com.evil.com'
CDATA   未修補: 'admin@ok.com.evil.com' 假修補: 'admin@ok.com.evil.com'
數值引用 未修補: 'admin@ok.com.evil.com' 假修補: 'admin@ok.com.evil.com'
```

讀懂這張表為什麼是「假修補破功」的鐵證：過濾註解**只對註解 payload 改變了行為**（把 `.text` 從截斷的 `admin@ok.com` 變成完整字串）；對 CDATA 和數值字元引用，它是個**無操作**——那兩種 payload 根本沒有註解可過濾，`.text` 本來就讀到完整字串。換句話說，這個修補只堵了它「想到的」那一種 payload，另外兩種從頭到尾沒被碰到。這就是為什麼追著 payload 打是打不完的 whack-a-mole。正確修法對準的是「驗的字串 = 用的字串」這個綁定，而不是某一種切斷字元。這正是 [Ch 23](./23-xml-signature-wrapping.md)「驗的 ≠ 用的」在文字層的同一個教訓。

再補一種 payload，說明「切斷點」不限於註解——**巢狀元素**同樣能讓 `.text` 截斷：

> **新增範例的環境**：以下幾段新程式在本機實測——Python 3.13.12、lxml 6.2.1（libxml2 2.11.9）、stdlib ElementTree。章首既有輸出不動。

```python
# ch24_nested.py（節錄）
frag = '<NameID>admin@ok.com<x>.evil.com</x></NameID>'
el = LET.fromstring(frag)
print("巢狀 lxml .text      ->", repr(el.text))
print("巢狀 lxml itertext() ->", repr(''.join(el.itertext())))
```

真實輸出：

```text
巢狀 lxml .text      -> 'admin@ok.com'
巢狀 lxml itertext() -> 'admin@ok.com.evil.com'
```

一個子元素 `<x>` 插在中間，lxml 的 `.text` 同樣只讀到第一段 `admin@ok.com`（後半變成 `<x>` 的 tail／內容），`itertext()` 串接才拿到完整字串。這第四種 payload（註解、CDATA、數值引用之外）再次證明：問題不在「哪個字元」，在「`.text` 這種『只取第一段文字』的抽取方式」本身——它對**任何**會在中途插入節點的結構都截斷。擋得掉註解、擋得掉 CDATA，擋不掉下一個你沒想到的結構。這就是為什麼修補必須對準抽取方式的一致性，而不是枚舉切斷字元。

## 對比與取捨

| 文字抽取方式 | 受註解影響 | 受 CDATA 影響 | 安全性 |
|---|---|---|---|
| lxml `.text`（第一段） | 是（被切斷） | 是 | 危險——不同 parser 結果不同 |
| 串接所有文字（itertext／textContent） | 否（註解不計入） | 需看是否含 CDATA 文字 | 較好，但仍要和驗章端一致 |
| 「過濾註解後再 `.text`」 | 擋了註解 | 否 | 假修補——換 payload 即繞回 |
| 從被驗章／被 C14N 的內容取值 | 不適用 | 不適用 | 最佳——驗的即用的 |

讀這張表的重點：**沒有一種「取文字方式」本身絕對安全——安全來自「驗章端和取值端用完全相同的抽取方式、或乾脆從被驗內容取值」。** 兩端只要有一絲不一致，攻擊者就有縫。這也是為什麼「少用自組 XML 流程、用成熟函式庫」是修補的大方向。

## 踩雷集錦

1. **錯誤直覺：「把 XML 註解過濾掉就修好了。」** 這是最常見的假修補。註解只是觸發「文字層分歧」的一種 payload；CDATA、數值字元引用、巢狀元素都能製造同樣的分歧。要修的是「兩端抽取不一致」，不是某個字元。
2. **錯誤直覺：「驗章和取值都在同一個函式裡，應該一致吧。」** 同一個函式裡也可能一處用 `.text`、一處用 `textContent`。一致性要明確驗證，不能假設。
3. **錯誤直覺：「Go／Python/Java 的標準 XML 庫是標準，round-trip 一定保真。」** Go 的 `encoding/xml` 公開已知 round-trip 不保真（前綴重寫、結構不對稱）；ET 預設丟註解、改前綴（本章實測）。「標準庫」不等於「round-trip 恆等」。
4. **邊界情況：命名空間前綴被 round-trip 改寫。** `a:` 變 `ns0:` 語意相同，但若下游有任何邏輯依賴前綴字面值（有些有），就出事。本章實測 ET 就會改。
5. **安全問題：驗章庫和應用用不同語言／不同 parser。** 微服務架構下，驗章在一個服務（某語言的 XML 庫）、取值在另一個服務（另一語言）——round-trip 分歧的溫床。跨語言處理同一份簽章 XML 是高危設計。
6. **錯誤直覺：「round-trip 恆等測試綠燈，就代表 parser 保真。」** 本章實測打臉：ET 刪了註解、改了前綴，卻仍通過「parse→ser→parse→ser 前後相等」的恆等測試（因為第一次序列化就把文件馴化成它的固定形狀）。自我恆等 ≠ 對原始保真。CI 要斷言的是「序列化 == 原始」或「跨 parser 序列化彼此相等」，不是自我恆等。
7. **錯誤直覺：「`.text` 讀到的就是這個元素的文字內容。」** lxml 的物件模型把元素文字拆成 `.text`（開頭到第一個子節點前）與每個子節點的 `.tail`（該子節點後到下一個節點前）。只要元素中途插入任何子節點（註解、CDATA 以外的元素、甚至處理指令），`.text` 就只拿到第一段。要「整個元素的文字」必須用 `itertext()`／`textContent` 串接——而且要和驗章端用同一種。

## 進階：再往深一層

把這一章放大看，它揭示了一個關於「可驗證資料格式」的普遍原則：**任何「先驗證整份文件、再用另一條路徑解析取值」的設計，都在驗證與使用之間留了一條 parser differential 的縫。** XML 因為格式複雜（實體、註解、CDATA、命名空間、C14N）把這條縫撐得特別大，但縫本身是結構性的。

```text
   安全的資料簽章應該長這樣：
     驗章 ──┐
            ├─ 兩者綁定在「同一個已解析、已正規化的物件」上
     取值 ──┘   驗的位元組 = 用的位元組 = 同一份

   出事的設計長這樣：
     原始 bytes ──┬─ parser A ─ 驗章（說有效）
                  └─ parser B ─ 取值（用到別的東西）
                     └ A、B 對同一份 bytes 解讀不同 = 縫
```

這也是為什麼業界在新系統上普遍轉向 **OIDC（OpenID Connect）取代 SAML**：OIDC 的 token 是 JWT——結構扁平的 JSON、簽章覆蓋整個緊湊字串、沒有實體／註解／C14N／子樹這些把縫撐大的機制。JWT 不是沒有自己的坑（`alg` 混淆、金鑰混淆，見 [`web_exploitation`](../web_exploitation/README.md) 與 [`cryptography`](../cryptography/README.md) 的 [Ch 24](../cryptography/24-digital-signatures-pki.md)），但它的攻擊面比 SAML 的 XML parser differential 小一個量級。格式的選擇本身就是一種防禦。

> 橫向對照：這條「驗證路徑 ≠ 使用路徑」的縫，和 [Ch 19](./19-request-smuggling-as-differential.md) 的 request smuggling（前端驗、後端執行，兩個 parser）、[Ch 3](./03-parser-differential-theory.md) 的 SSRF 分歧（檢查 host A、連線 host B）是同一個骨架。Part 4 到這裡，你應該能在任何「驗證與使用分兩條路徑」的系統裡自動看到它。

## 動手練習

1. **換 payload 打假修補。** 把 `ch24_roundtrip.py` 的 `<!---->` 換成 `<![CDATA[x]]>`、換成數值字元引用 `&#46;`（`.`），觀察 lxml `.text` 與 `itertext()` 是否仍分歧。驗證「過濾註解」為什麼擋不住——因為換個 payload 分歧就回來。
2. **做一致性斷言。** 寫一個函式，對同一份 NameID 文件同時用 lxml `.text`、lxml `itertext`、ET `.text` 三種抽取，若三者結果不全等就 raise。這是把「兩端一致」變成可執行檢查的最小版——放進 CI 就是本章的偵測。
3. **round-trip 恆等測試。** 對一批 XML 測資，寫 `parse → serialize → parse → serialize`，檢查第一次和第二次序列化的 bytes 是否相等（恆等性）。不相等的樣本，就是這個 parser 在這份輸入上「不保真」的證據。這是練習 D 的核心子題。
4. **分辨「自我恆等」與「對原始保真」。** 把練習 3 的測試擴成兩個斷言：(a) 第一次序列化 == 原始 bytes；(b) 第一次 == 第二次序列化。用含註解的 `<a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>` 餵 ET，確認它 (a) 失敗、(b) 通過——親手複現本章「只測自我恆等會放過丟資料的 parser」。這一步讓你之後寫 CI 時不會掛錯斷言。
5. **跨 parser 抽取一致性斷言。** 實作本章 `ch24_consistency.py` 的 `consistency()`，對 `<NameID>a<x>b</x></NameID>`（巢狀元素）與 `<NameID>a<!---->b</NameID>`（註解）各跑一次，確認兩者都被標 `一致?False`。體會「換 payload、同樣分歧」——問題在抽取方式，不在字元。

## 偵測與修補

**偵測（把 round-trip 與抽取一致性變成 CI 門檻）**：

- **round-trip 一致性測試放 CI**：對驗章流程會碰到的 XML（或一組刻意踩邊角的測資：含註解、CDATA、巢狀、未用命名空間），斷言序列化結果一致。但這裡有一個**容易做錯的陷阱**，值得單獨實測清楚——「自我恆等」和「對原始保真」是兩件事：

```python
# ch24_fidelity.py（節錄）
src = b'<a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>'
lx = LET.tostring(LET.fromstring(src))
et = ET.tostring(ET.fromstring(src))
print("ET   保真(==原始)?", et == src)                       # 對原始保真嗎
print("ET   二次恆等?   ", ET.tostring(ET.fromstring(et)) == et)  # 自己對自己恆等嗎
print("跨 parser 相等?  ", lx == et)
```

真實輸出：

```text
ET   保真(==原始)? False
ET   二次恆等?    True
跨 parser 相等?   False
```

讀懂這三行的教訓：ET 把註解刪了、前綴改成 `ns0`，所以它**對原始並不保真**（`False`）；但你若只測「parse→serialize→parse→serialize，前後兩次序列化相等嗎」，ET 會**通過**（二次恆等 `True`）——因為第一次序列化已經把文件「馴化」成 ET 的固定形狀，第二次當然一樣。換句話說，**只測自我恆等會漏掉一個丟資料的 parser**。真正有意義的 CI 斷言是兩個：(1)「第一次序列化 == 原始 bytes」（保真），或 (2)「兩個 parser 的序列化彼此相等」（跨 parser 一致，上面 `False` 直接命中）。把這一條記進 CI，別被「恆等測試綠燈」騙了。
- **跨 parser 文字抽取差分**：對 NameID／屬性值這類安全關鍵欄位，用系統裡所有會碰它的 parser 各抽一次文字，比對。不一致即告警——練習 D 的 `roundtrip_differ.py` 就做這件事（它對 `<NameID>admin@trusted.com<!---->.evil.com</NameID>` 會標「文字切斷」）。這是它的最小可跑版：

```python
# ch24_consistency.py — 跨抽取一致性斷言
def consistency(frag):
    vals = {
      'lxml.text':     LET.fromstring(frag.encode()).text,
      'lxml.itertext': ''.join(LET.fromstring(frag.encode()).itertext()),
      'ET.text':       ET.fromstring(frag).text,
    }
    return len(set(vals.values())) == 1, vals
```

真實輸出（含註解的 NameID vs 乾淨的 NameID）：

```text
一致?False  {'lxml.text': 'admin@trusted.com', 'lxml.itertext': 'admin@trusted.com.evil.com', 'ET.text': 'admin@trusted.com.evil.com'}
一致?True   {'lxml.text': 'plain@ok.com', 'lxml.itertext': 'plain@ok.com', 'ET.text': 'plain@ok.com'}
```

含註解那份三種抽取讀出兩個不同字串、`一致?False`——這就是把「兩端抽取是否一致」變成一個布林警報。把它掛在信任邊界上，任何安全關鍵欄位只要三種抽取讀出不只一個值，就拒收或告警。注意這不是認證判斷（別用它決定登入成誰），而是「這份文件含有會讓不同 parser 分歧的結構」的早期訊號。
- **掃「驗章」與「取值」是否同源**：在 code audit（[Ch 38](./38-confusion-in-code-audit.md)）裡，找出所有「驗 SAML 簽章」與「讀 SAML 欄位」的程式點，確認它們用同一個 parser、同一種抽取、且取值發生在驗章之後並基於被驗內容。不同源就是結構性風險。

**修補（讓驗的字串 = 用的字串）**：

- **驗章後從被驗內容取值**：和 [Ch 23](./23-xml-signature-wrapping.md) 同一條第一原則。驗章庫驗完，從它正規化／擔保的那份內容取 NameID，不回頭重讀原始文件。
- **退而求其次：兩端用完全相同的抽取方式**。做不到「從被驗內容取值」時，至少讓驗章端與取值端都用「串接全部文字子節點」（`itertext`／`textContent`）。實測它把本章的分歧抹平：

```python
# ch24_goodfix.py（節錄）— 兩端都用 itertext
def full_text(frag, parser):
    if parser == 'lxml': return ''.join(LET.fromstring(frag.encode()).itertext())
    return ''.join(ET.fromstring(frag).itertext())
```

真實輸出（註解與巢狀兩種 payload）：

```text
lxml='admin@trusted.com.evil.com'  ET='admin@trusted.com.evil.com'  一致?True
lxml='admin@ok.com.evil.com'       ET='admin@ok.com.evil.com'       一致?True
```

兩個 parser、兩種 payload 都收斂到同一字串、`一致?True`——分歧消失。但要清楚這只是**次佳解**：它讓「讀出來的字串」一致，卻沒保證「這個字串就是被簽章擔保的那段」。若攻擊者連 XSW（[Ch 23](./23-xml-signature-wrapping.md)）一起上，讓你一致地讀到「錯的那個節點」，一致抽取也救不了。所以能做到「從被驗內容取值」就別停在這一步。
- **少用自組 XML 流程**：別用「通用 XML 庫 + 應用自己抽文字」的手搓組合。用 `python3-saml`／`xmlsec` 這類已針對這系列 CVE 修補過的成熟庫，並確認版本在修補之後。
- **釘死函式庫版本**：這系列 bug 的可利用性和 libxml2／各 SAML 庫的版本綁得很死（本章在 libxml2 2.14.6 上實測）。把版本釘死、納入相依性掃描（呼應 [`sbom`](../sbom/README.md) 的思路），有新 CVE 時能即時知道。
- **用 OIDC 取代 SAML**：新系統的根本解。扁平 JSON + 整串簽章，消除 XML parser differential 這整類縫。既有 SAML 系統無法立刻換時，前三條是過渡防線。
- **schema 驗證 + 收斂輸入**：驗章前先用嚴格 XSD 驗證並正規化（去註解、固定 C14N），讓進入驗章的文件已無歧義來源——把 [Ch 21](./21-xml-parsing-abyss.md)、[Ch 22](./22-xml-canonicalization.md) 的修補串起來用。

## 本章重點整理

- 本章的分歧在**文字層**：驗章和取值看同一個節點，但兩個 parser 對「這個節點的文字是什麼」讀出不同字串。比 XSW 的節點層錯位更細。
- 實測根因（CVE-2017-11427 一族）：`<NameID>admin@trusted.com<!---->.attacker.com</NameID>`，lxml `.text` 讀到 `admin@trusted.com`、ET `.text` 讀到 `admin@trusted.com.attacker.com`——同一節點、兩個身分。
- round-trip 分歧：lxml 原樣保留、ET 刪註解又改前綴，parse→serialize 後 bytes 不同。GitHub Enterprise（libxml2）、Mattermost（Go encoding/xml）是同骨架的公開案例（Go 側未實測，依揭露陳述）。
- 官方 patch 的教訓：「過濾註解」是假修補，正解是「驗的字串 = 用的字串」——一致抽取或從被驗內容取值。
- 切斷點不限於註解：巢狀元素 `<NameID>a<x>b</x></NameID>` 同樣讓 lxml `.text` 截斷到 `a`——問題在「只取第一段」的抽取方式，不在某個字元。
- CI 陷阱：自我恆等測試（parse→ser→parse→ser 前後相等）會放過一個丟資料的 parser（ET 刪註解卻通過）；要測的是「對原始保真」或「跨 parser 一致」。
- 機制根源在 parser 事件層：lxml 把註解具現成節點、expat/ET 預設丟棄註解事件，於是前後文字一邊被牆隔開、一邊黏成一段——同一串位元組讀出兩個值。
- 修補大方向：round-trip 一致性測試進 CI（測保真／跨 parser 一致，不是自我恆等）、少用自組 XML、釘死函式庫版本、能換就換 OIDC。

## 自我檢核

- [ ] 能解釋本章的分歧（文字層）和 [Ch 23](./23-xml-signature-wrapping.md) XSW（節點層）的差別。
- [ ] 能說明為什麼 lxml `.text` 和 ET `.text` 對同一個含註解的 NameID 讀出不同值。
- [ ] 能解釋 round-trip 分歧如何讓「被簽 bytes」和「下游處理 bytes」分家。
- [ ] 能說出為什麼「過濾註解」是假修補，正解是什麼。
- [ ] 能設計一個放進 CI 的 round-trip 測試，並說明為什麼「自我恆等」是錯的斷言、「對原始保真／跨 parser 一致」才對。
- [ ] 能說明 lxml 的 `.text`／`.tail` 模型為什麼讓任何中途插入的子節點都造成截斷。
- [ ] 能說出為什麼 OIDC 的攻擊面比 SAML 的 XML parser differential 小。
- [ ] 能用 parser 事件層（註解事件要不要落地成節點）解釋 lxml 與 ET 的 `.text` 分歧，並說明為什麼「過濾註解」擋不住巢狀元素。

## 延伸閱讀

### 部落格 / 研究（post-mortem 原文）

- **[Duo Finds SAML Vulnerabilities Affecting Multiple Implementations](https://duo.com/blog/duo-finds-saml-vulnerabilities-affecting-multiple-implementations)** — Kelby Ludwig（Duo Labs，2018）
  - **這篇說什麼**：本章核心案例的原始揭露。詳述 XML 註解如何讓不同的文字正規化方式分歧，繞過多個 SAML 庫的身分比對；對應 CVE-2017-11427 等。
  - **讀哪裡**：「Canonicalization」與「The Vulnerability」兩節是根因精華，和本章 lxml vs ET 實測直接對應；受影響清單看它如何橫跨多語言實作。
  - **為什麼值得讀**：它是「同一節點、不同 parser、不同文字」這個機制最清楚的一手說明，也示範了負責任揭露與協調修補的流程。

- **[XML parsing round-trip 類 SAML 繞過（PortSwigger Research，SAML/parser 系列）](https://portswigger.net/research)**
  - **這篇說什麼**：PortSwigger 的 parser differential 與 SAML 研究線，涵蓋 round-trip 不保真導致的驗證繞過（task 提到的「SAML roulette」一類）。
  - **讀哪裡**：搜 "SAML" 與 "parser" 標籤；看它如何用差分方法系統性找這類縫。
  - **為什麼值得讀**：把本章的 Python 縮影放大到真實 SP／IdP 規模的研究方法，是 [Ch 37](./37-fuzzing-parser-differentials.md) 的實戰範本。

### 函式庫文件（理解分歧的機制根源）

- **[lxml — The `.text` and `.tail` properties（lxml.de tutorial / API）](https://lxml.de/tutorial.html#elements-contain-text)**
  - **讀哪裡**：tutorial 裡解釋 `text`／`tail` 如何把「元素文字」切成開頭段與各子節點後綴段的那一節。
  - **學什麼**：為什麼中途插入任何節點（註解、子元素）都讓 `.text` 只拿第一段——本章事件層機制與巢狀 payload 的直接依據。
  - **前提**：本章的 lxml vs ET 實測；配合 Python 官方 `xml.etree.ElementTree` 文件裡「expat 預設不保留註解」一併看，就能解釋兩個 parser 為何對同一節點讀出不同字串。

### 官方文件 / CVE

- **[CVE-2017-11427（NVD）](https://nvd.nist.gov/vuln/detail/CVE-2017-11427)** 與 python3-saml 的修補 commit
  - **讀哪裡**：NVD 的描述 + GitHub 上的修補 diff——看官方實際改了哪幾行，對照本章「正確修法」。
  - **和本章的關聯**：post-mortem 的「官方怎麼 patch」一節的實證；也是釘死版本時要盯的基準。

### 書籍 / 規格

- **[Security Assertion Markup Language (SAML) V2.0 Technical Overview（OASIS）](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html)**
  - **這本的定位**：想把 SP／IdP／Assertion 流程補完整時的權威參考。
  - **讀哪幾節**：Web Browser SSO Profile 一節，看 Assertion 在哪一步被驗、在哪一步被取值——本章「兩條路徑」的完整脈絡。

Part 4 的 XML 半部到此收束：你看完了實體（資料變程式）、C14N（位元組等價）、XSW（節點錯位）、parser differential（文字錯位）這條完整的線。下一章離開 XML，進入 JSON／YAML——它們沒有實體與 C14N 的複雜度，但有自己的歧義：重複鍵、型別混淆、YAML 1.1 的 `no` 變 `false`。

→ [Ch 25 JSON／YAML 解析差異](./25-json-yaml-differentials.md)
