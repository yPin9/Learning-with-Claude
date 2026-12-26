# Ch 23 — XML signature wrapping（XSW）

> **目標**：搞懂 XSW（XML signature wrapping，XML 簽章包裝）的分歧核心——**同一份文件，「驗章 parser 看到的節點」和「業務取值 parser 看到的節點」可以是不同的節點**。用一份含兩個 Assertion 的文件、三個取值 XPath，親眼看它們取到不同身分。全章只示意這個分歧、不給可運作的認證繞過文件；影響（身分偽冒）概念帶過。收在：用 SAMLRaider 類工具檢查、「驗章後用被驗章的那個節點取值」、schema 驗證、唯一 Assertion、用成熟函式庫（libxmlsec）、驗章與取值綁定同節點。

> **環境**：WSL2 Ubuntu（Python 3.10.12）、`lxml` 6.2.1。本章的「類 SAML」文件是**示意用的最小結構**，不是可送進任何真實 IdP／SP 的訊息；XPath 分歧實測於本機。

## 為什麼需要這個？

[Ch 22](./22-xml-canonicalization.md) 留下一個伏筆：XML 簽章驗的是「某一段子樹」，應用程式信任的也是「某一段子樹」——問題在於**這兩段可能不是同一段**。XSW 就是把這個「可能」變成「必然」的技術。

先想清楚攻擊者的困境，才懂 XSW 為什麼長這樣。一份被簽的 SAML Assertion（斷言，IdP 對「這個使用者是誰」的背書）的簽章，保護的是 Assertion 的內容。攻擊者想把 `user=alice` 改成 `user=admin`，但一改內容，canonical bytes 變、雜湊變、簽章立刻失效。[Ch 22](./22-xml-canonicalization.md) 教過：想改被簽內容又維持雜湊不變，等於要找雜湊碰撞，實務上不可能。

於是攻擊者換個思路：**不改被簽的那段，而是在文件裡「多放一段」自己的內容，再想辦法讓驗章和取值看向不同的段。** 驗章庫去驗那段「真的有簽章、沒被動過」的 Assertion（alice），驗過了、回報「簽章有效」；應用程式卻去讀另一段「攻擊者新增、沒簽章」的 Assertion（admin）。簽章明明只擔保了 alice，應用卻信了 admin——簽章被「繞過」了，而它本身從頭到尾都是有效的。

這就是為什麼 XSW 這麼難防：**沒有任何簽章被偽造，碰撞也沒發生，密碼學完全正確。** 洞不在密碼學，在「驗章看的節點」和「取值看的節點」之間那道 parser 分歧——完全是 [Ch 3](./03-parser-differential-theory.md) 的骨架，只是這次兩個「parser」是同一份文件上的兩個 XPath／兩套節點定位邏輯。

## 先建立直覺

把文件想成一疊文件夾，每個夾子是一個 Assertion。其中一個夾子貼了防偽封條（簽章），寫著 alice。驗章的人只檢查「有封條的那個夾子，封條完好嗎」——完好，放行。取件的人卻被指引去拿「最上面那個夾子」——而攻擊者把一個沒封條、寫著 admin 的夾子放到了最上面。

```text
   一份文件，兩個 Assertion
   ┌──────────────────────────────────────┐
   │  <Assertion> user=admin </Assertion>  │ ← 攻擊者新增，無簽章
   │  <Assertion> user=alice               │ ← 原始，有簽章且驗得過
   │     <Signature/> </Assertion>         │
   └──────────────────────────────────────┘
        │                          │
   驗章 parser                 取值 parser
   「找有 Signature 的那個」    「抓第一個 Assertion」
   → 看到 alice（簽章有效✓）    → 看到 admin
        └──────────┬───────────────┘
                   ▼
   驗章說「有效」，應用信了 admin —— 同一份文件，兩個節點
```

XSW 的各種變體（移動 Signature、複製 Assertion、改 ID、套不同層的包裝），本質都是同一件事：**製造「有簽章的節點」和「被取值的節點」的錯位。** 這一章只把這個錯位用 XPath 示意出來，讓你看懂它的形狀，好去偵測與修補——不組任何能送進真實系統的訊息。

> 如果「分歧有方向性：驗證側看安全值、執行側看危險值」對你還模糊，先回看 [Ch 3](./03-parser-differential-theory.md) 的同名小節。XSW 是它最純粹的實例。

## 核心概念：同一份文件，三個 XPath，三個身分

直接做出分歧。一份「類 SAML」文件，兩個 Assertion：`_injected`（user=admin，無簽章）和 `_signed`（user=alice，有一個標記 Signature）。我們用三種常見的「取 user」策略各取一次：

```python
# ch23_xsw.py
import lxml.etree as LET

doc = b'''<Response>
  <Assertion ID="_injected"><Subject><user>admin</user></Subject></Assertion>
  <Assertion ID="_signed"><Subject><user>alice</user></Subject>
    <Signature>covers ID=_signed</Signature>
  </Assertion>
</Response>'''

root = LET.fromstring(doc)
first_user  = root.xpath('//Assertion[1]//user/text()')[0]        # 抓第一個 Assertion
signed_user = root.xpath('//Assertion[Signature]//user/text()')[0] # 抓帶 Signature 的
last_user   = root.xpath('(//user/text())[last()]')[0]            # 抓最後一個 user

print("策略1  //Assertion[1]          看到 user =", first_user)
print("策略2  //Assertion[Signature]  看到 user =", signed_user)
print("策略3  (//user)[last()]        看到 user =", last_user)
print("三個策略取到不同身分?", len({first_user, signed_user, last_user}) > 1)
```

真實輸出：

```text
策略1  //Assertion[1]          看到 user = admin
策略2  //Assertion[Signature]  看到 user = alice
策略3  (//user)[last()]        看到 user = alice

三個策略對同一份文件取到不同身分? True
```

這就是 XSW 的分歧核心，逐行讀懂：

- **策略 1（抓第一個 Assertion）** → `admin`。很多應用的業務邏輯就是這樣寫的：「拿到 Response，取第一個／唯一一個 Assertion 的 user」。它看到的是攻擊者插進去的那個。
- **策略 2（抓帶 Signature 的 Assertion）** → `alice`。這是驗章邏輯該看的：簽章擔保的是 alice 這段。
- **策略 3（抓最後一個 user）** → `alice`。又一種常見寫法，這次剛好和策略 2 同隊。

關鍵不在「哪個策略對」，而在：**策略 1 和策略 2 看到不同的 user。** 如果一個系統**用策略 2 驗章**（確認「有個 Assertion 簽章有效」）、**用策略 1 取值**（決定「登入成哪個身分」），那麼驗章驗的是 alice、應用信的是 admin。同一份 bytes、兩個 XPath、兩個身分——錯位達成。

注意策略 3 和策略 2 這次同隊，但換一種 XSW 排版（把 injected 放到最後）就會把策略 3 拉到 admin 那邊。這呼應 [Ch 3](./03-parser-differential-theory.md) 的「多方差分：分裂線比是否分歧更有訊息」——攻擊者要做的，就是讓「驗章用的策略」和「取值用的策略」剛好分到不同隊。XSW 的各種變體，就是在窮舉能製造這條分裂線的排版。

## 底層機制：錯位從哪裡來

為什麼驗章和取值會用不同的定位邏輯？因為它們是**兩段獨立的程式碼，各自決定「哪個節點重要」**，而且常常：

```text
   驗章庫（第三方 XML-DSig 實作）
     └─ 它的工作：找到 <Signature>，照 Reference URI 找到被簽節點，
        C14N、算雜湊、比 DigestValue、驗簽章金鑰。
        它回報一個布林：「有一個有效簽章」——但通常不告訴應用「是哪個節點」。

   應用程式（你的登入邏輯）
     └─ 它的工作：從 Response 裡「找 Assertion」取 user。
        它用自己的 XPath／getElementsByTagName／物件映射，
        完全不知道驗章庫剛剛驗的是哪個節點。

   斷點：驗章庫回「有效」，應用自己去找節點 —— 兩邊沒有共享「是哪個節點」
```

這個斷點是 XSW 的溫床。只要驗章庫「只回布林、不回節點」，應用就只能自己再找一次節點，而「再找一次」用的定位邏輯幾乎不可能和驗章庫內部完全一致。攻擊者就擠進這條縫。

XSW 的經典變體就是在玩這個「再找一次」的歧義：

- **複製 Assertion + 改 ID**：留著有簽章的原 Assertion，複製一份改掉內容與 ID，讓「按 ID 找」和「按位置找」分岔。
- **移動 Signature**：把 Signature 搬到一個包裝元素裡，讓驗章庫仍找得到它、但它在文件樹裡的「所屬 Assertion」變了。
- **套娃包裝**：在合法 Response 外再包一層，或把被簽 Assertion 塞進一個不會被取值邏輯走到的角落（例如 `<Object>`、`<Extensions>`）。

這些變體我們只講形狀、不給可送出的文件。它們全都服務同一個目的：**讓驗章 parser 和取值 parser 對「哪個是『那個』Assertion」產生分歧。** 影響等級：**身分偽冒（authentication bypass）**——攻擊者能登入成任意使用者，含管理員。這也是為什麼 SAML 的 XSW 被歸為 critical；但本課到「分歧如何產生」為止，利用鏈請見原始研究。

把斷點再放大一格，看驗章庫內部「從簽章走到被簽節點」的那一步到底怎麼走——這一步正是攻擊者要插進去的縫：

```text
   驗章庫拿到 <Signature> 後的節點解析流程：
     1. 讀 <SignedInfo> 裡每個 <Reference URI="#_s">
     2. 把 "#_s" 解析成「ID 屬性等於 _s 的那個元素」
          ↑ 但「哪個屬性算 ID」要靠 schema／DTD／xml:id／庫的預設清單決定
          ↑ 若沒載入 schema，庫可能用自己寫死的一組屬性名（ID/Id/AssertionID…）
     3. 對那個元素套 <Transforms>（enveloped + C14N）→ 算 DigestValue
     4. 回報「簽章有效」——此時庫「心裡」知道是哪個節點，
        但介面只吐一個布林，那個「哪個節點」的資訊就地蒸發
```

縫在第 2 步和第 4 步：第 2 步「`#_s` 到底指哪個元素」依賴「哪個屬性算 ID」這個**在沒有 schema 時由各庫各自約定**的判斷；第 4 步庫明明算出了「是哪個節點」，卻只把布林交出去，逼應用在步驟外**再獨立定位一次**。攻擊者不需要攻破任何一步的密碼學，只要讓「庫在第 2 步認定的節點」和「應用事後自己找的節點」不是同一個——前面所有變體都是在製造這個「兩次定位結果不同」。這也說明了為什麼修補的第一原則是「讓第 4 步把節點本身交出來」：一旦應用拿到的是庫驗的那個節點物件，就沒有「再定位一次」的機會。

### ID 碰撞：最隱晦的錯位來源

前面的策略 2 用「帶 Signature 的 Assertion」定位，看起來穩。但 XML-DSig 實際上是用 `<Reference URI="#_x">` 按 **ID 屬性**定位被簽節點的——而「哪個是 ID 屬性」「ID 重複時指到誰」本身就是歧義。我們讓兩個 Assertion 宣告**同一個 ID**，看「按 ID 取值」會怎樣：

```python
# ch23_idcollision.py
doc = b'''<Response>
  <Assertion ID="_x"><user>admin</user></Assertion>
  <Assertion ID="_x"><user>alice</user><Signature/></Assertion>
</Response>'''
root = LET.fromstring(doc)
by_id = root.xpath('//Assertion[@ID="_x"]/user/text()')
print("按 @ID='_x' 取到的清單:", by_id)
print("  多數程式只取 [0]:", by_id[0])
print("  帶 Signature 的  :", root.xpath('//Assertion[Signature]/user/text()')[0])
```

真實輸出：

```text
按 @ID='_x' 取到的 user 清單: ['admin', 'alice']
  第一個 (多數程式只取 [0]): admin
  帶 Signature 的那個       : alice
  兩者相同? False
```

兩個 Assertion 共用 `ID="_x"`，`//Assertion[@ID="_x"]` **同時匹配到兩個**，回傳 `['admin', 'alice']`。絕大多數程式碼拿到清單只取 `[0]`——於是「按 ID 取值」拿到 `admin`，而「帶 Signature 的那個」是 `alice`。這就是踩雷 4 的具體長相：XML 的 ID 本該全文件唯一（schema 層的約束），但一旦 parser 不強制唯一、而驗章庫與取值邏輯對「`#_x` 到底指哪個」各有各的解讀（取首個、取最後、按 schema 認定……），錯位就成立。這也是為什麼修補要同時做「schema 驗證（強制 ID 唯一）」和「驗章後用被驗節點取值（不自己按 ID 再找）」——兩條缺一不可。

### 套娃包裝：把被簽 Assertion 藏進取值邏輯走不到的角落

前兩個例子的 injected 和 signed 都是 `<Response>` 的直接子節點，靠順序或 ID 製造錯位。更陰險的一類變體是**包裝（wrapping）**：把真正被簽的 Assertion 塞進一個取值邏輯通常不會走進去的容器（`<Extensions>`、`<Object>`、自訂的包裝元素），讓「抓直接子節點」的取值邏輯根本看不到它，卻又讓「全文件搜尋」的驗章邏輯仍找得到它。

> **新增範例的環境**：以下幾段新程式在本機實測——Python 3.13.12、lxml 6.2.1（libxml2 2.11.9）。章首既有輸出不動。

```python
# ch23_wrap.py（節錄）— 被簽 Assertion 被藏進 <Extensions>
doc = b'''<Response>
  <Assertion ID="_injected"><Subject><user>admin</user></Subject></Assertion>
  <Extensions>
    <Assertion ID="_signed"><Subject><user>alice</user></Subject>
      <Signature>covers _signed</Signature>
    </Assertion>
  </Extensions>
</Response>'''
root = LET.fromstring(doc)
print("/Response/Assertion[1]  :", root.xpath('/Response/Assertion[1]//user/text()')[0])
print("//Assertion[1]          :", root.xpath('//Assertion[1]//user/text()')[0])
print("//Assertion[Signature]  :", root.xpath('//Assertion[Signature]//user/text()')[0])
```

真實輸出：

```text
/Response/Assertion[1]  : admin
//Assertion[1]          : admin
//Assertion[Signature]  : alice
```

把兩種取值邏輯的「搜尋範圍」畫出來，一眼就看懂錯位：

```text
   Response
   ├─ Assertion(_injected, admin)      ← /Response/Assertion[1] 到這裡就停（直接子節點）
   └─ Extensions
        └─ Assertion(_signed, alice)   ← //Assertion[Signature] 挖得進來（後代軸）
             └─ Signature
   取值用 /（直接子）：admin   驗章用 //（後代）：alice   → 錯位
```

讀懂這次的錯位怎麼來的：被簽的 `alice` Assertion 被包進 `<Extensions>`，不再是 `<Response>` 的直接子節點。於是**「取直接子節點的第一個」（`/Response/Assertion[1]`）完全看不到它**，只看到攻擊者放在正常位置的 `admin`；而「全文件找帶 Signature 的」仍挖得進 `<Extensions>`、看到 `alice`。這一招的狠處在於：它不靠順序、不靠 ID 重複，純靠「驗章庫的搜尋範圍比取值邏輯深」。只要驗章用 `//`（後代軸）而取值用 `/`（直接子節點），包裝就成立——而這兩種寫法在真實程式裡混用極常見。這也是為什麼踩雷 2 說「只數 Assertion 數量擋不住」：包裝變體裡 Assertion 數量可以完全正常（仍是兩個，甚至配合刪除可做到一個在預期位置），數量檢查對它無效。

## 對比與取捨

| 節點定位方式 | 驗章庫常用 | 應用常用 | XSW 可乘之機 |
|---|---|---|---|
| 按 Reference URI（`#id`）找 | 是 | 偶爾 | ID 重複／ID 屬性認定不同 → 指到不同節點 |
| 按標籤名找第一個 | 否 | 常見 | 插入的節點排在前面就中 |
| 按文件位置（XPath 絕對路徑） | 偶爾 | 偶爾 | 包裝改變路徑 → 驗章與取值走到不同節點 |
| 回傳「被驗章的節點物件」本身 | **理想** | **理想** | 幾乎無——驗的即用的 |

讀這張表的重點：**前三種定位方式都讓「驗章」和「取值」各自獨立找節點，縫就在那裡；只有最後一種（驗章庫直接把『被驗章的那個節點』交給應用、應用只從它取值）能從根本消除錯位。** 這就是修補小節「驗章與取值綁定同節點」的技術含義，也是成熟函式庫（libxmlsec）和手搓方案的本質差別。

## 踩雷集錦

1. **錯誤直覺：「簽章驗過了，文件內容就是可信的。」** 簽章只擔保「被簽的那段」沒被動過，不擔保「你取值的那段」就是被簽的那段。驗過 ≠ 你讀的是被驗的。這是 XSW 的一句話總結。
2. **錯誤直覺：「只要檢查 Assertion 的數量就能擋。」** 數量只是其中一種變體（複製）。移動 Signature、套娃包裝都可以不增加 Assertion 數。數量檢查是必要不充分。
3. **錯誤直覺：「用了知名驗章庫就安全。」** 很多庫只負責「驗簽章」，把「取哪個節點」留給應用——斷點就在交接處。安全與否取決於你**有沒有從『庫驗過的那個節點』取值**，而不是庫本身。
4. **邊界情況：ID 屬性的認定。** XML-DSig 靠 `URI="#id"` 定位被簽節點，但「哪個屬性算 ID」要靠 schema 或 `xml:id`。若驗章庫和取值邏輯對「哪個是 ID 屬性」認定不同，兩個 `#id` 可以指到不同節點——這是最隱晦的一種錯位。
5. **安全問題：先取值、後驗章，或兩者用不同 parser。** 哪怕都用同一份文件，只要「取值」這個動作獨立於「驗章」發生（不同時間、不同 parser、不同 XPath），錯位就有空間。順序與綁定都要對。
6. **邊界情況：`//`（後代軸）和 `/`（直接子節點）混用。** 本章套娃實測顯示，光是「驗章用 `//Assertion` 搜全樹、取值用 `/Response/Assertion` 只看直接子節點」這個隨手的寫法差異，就足以讓包裝變體成立——驗章挖得進 `<Extensions>`，取值看不到。code review 時，驗章側與取值側的節點定位 XPath 要逐字比對軸（axis）是否一致，不是比對「看起來像不像」。
7. **錯誤直覺：「schema 驗證過了就不會有 XSW。」** schema 能壓掉「多一個 Assertion」「冒出不該有的包裝元素」這類排版，是必要的一層；但 schema 驗證的對象是「整份文件」，它不保證「驗章庫驗的那個節點 = 取值用的那個節點」。schema 收斂結構、綁定消除錯位，兩者是不同層的事，不能互相取代。

## 進階：再往深一層

XSW 之所以長命（2012 年提出，至今仍週期性在各家 SAML 實作復發），根因是 **SAML／XML-DSig 的設計把「驗章」和「取用」拆成兩個天然分離的關注點**，而安全要求它們必須看同一個節點——這是設計與安全需求的結構性矛盾，不是哪個實作的疏忽。

深一層看，XSW 其實是一個更普遍問題的 XML 特例：**「驗證的對象」與「使用的對象」的綁定問題（TOCTOU 的資料版）。** 你驗證了 X，但真正使用的是 Y，而 X 和 Y 的綁定沒被保證。這個 pattern 在別處也反覆出現：

```text
   同構的「驗的 ≠ 用的」錯位：
     XSW             驗了有簽章的 Assertion，用了另一個 Assertion
     JWT alg 混淆    驗了某金鑰，token 指定用另一種演算法
     TOCTOU 檔案     檢查了路徑 X 的權限，開啟時 X 已被換成 Y
     本課 SSRF 分歧  檢查了 host A，連線連到 host B
```

認出這個共同骨架，你就會在 code review 時對任何「先驗證、後使用，但中間沒綁定」的結構起戒心——這正是 [Ch 4](./04-attacker-mental-model.md) 攻擊者心智模型的核心反射，也是 [`code_auditing`](../code_auditing/README.md) 要訓練的審計直覺。

XSW 之所以「修了又犯」還有一個工程上的理由值得點出：**修補常常修在錯的層**。常見的失敗修法是「加一條檢查：Response 下只能有一個 Assertion」——它擋掉複製變體，但對套娃（本章實測：Assertion 仍可維持預期數量）與移動 Signature 無效，於是半年後換個變體又中。真正把整類變體一次關掉的，是結構上的改動：讓「驗章回傳的節點」就是「取值讀的節點」，中間沒有第二次定位。前者是 whack-a-mole（打地鼠，見 [Ch 24](./24-saml-parser-differential.md) 的假修補），後者是拔插頭。每次看到一個 XSW 修補，先問它修在「擋某一種排版」還是「消除再定位」——這個問題本身就是本章給你的 review 透鏡。

> 橫向對照：JWT 的 `alg` 混淆、金鑰混淆攻擊在 [`web_exploitation`](../web_exploitation/README.md) 與 [`cryptography`](../cryptography/README.md) 的 [Ch 24](../cryptography/24-digital-signatures-pki.md) 有討論；它和 XSW 是同一個「驗的 ≠ 用的」家族的不同成員。

## 動手練習

1. **換排版、翻轉分裂線。** 把 `ch23_xsw.py` 的兩個 Assertion 對調順序（signed 在前、injected 在後），重跑，觀察哪些策略的結果跟著翻、哪些不翻。目標是能**預測**「給定一種取值策略，攻擊者該把 injected 放哪」才能製造錯位。
2. **加一個『按 ID 取』的策略。** 加入 `root.xpath('//Assertion[@ID="_signed"]//user/text()')`，再造一份「兩個 Assertion 都叫 `ID="_signed"`」的文件，觀察 lxml 的 `@ID` 比對取到哪個。這示範踩雷 4 的 ID 認定歧義。
3. **寫一個 XSW 前兆偵測器（紙上到程式）。** 定義「可疑」：文件裡安全關鍵節點（Assertion／Subject／NameID／Signature）出現多於一個、或 Signature 不是其所擔保 Assertion 的直接子節點。把它寫成一個 lxml XPath 檢查，對一批測資標紅。這是練習 D 的一個子題。
4. **用套娃變體打穿你的偵測器。** 拿你在練習 3 寫的偵測器，試著造一份它**抓不到**的套娃文件：例如把被簽 Assertion 藏進一個偵測器沒列進檢查的容器、或讓 Assertion 數量維持正常。這一步的目的不是真的繞過什麼，而是體會「偵測器只擋它想到的形狀」——每補一條規則，就去找下一個它沒想到的排版。這正是偵測（枚舉形狀）和修補（綁定節點）在防禦力上的本質差距。
5. **把 `//` 改成 `/`，看分裂線怎麼動。** 以本章套娃實測為基礎，把取值 XPath 在 `//Assertion[1]` 與 `/Response/Assertion[1]` 之間切換，觀察被簽 Assertion 藏在不同深度時結果怎麼翻。目標是能一眼看出「驗章與取值的軸不一致」在 code review 裡長什麼樣。

## 偵測與修補

**偵測（在驗章流程旁邊架一道獨立檢查）**：

- **用 SAMLRaider 類工具檢查**：Burp 的 SAML Raider、或自寫的檢查器，對每一份進來的 SAML Response 掃「Assertion／Signature 的數量與相對位置」。多個 Assertion、Signature 位置異常、同名 ID 重複——這些都是 XSW 的指紋。把它做成閘道上的被動偵測。
- **結構斷言偵測**：在信任邊界上強制一組結構規則並記錄違反：Response 下**恰好一個** Assertion；Signature 是其所簽 Assertion 的直接子節點；被簽節點的 ID 在全文件唯一。任何違反都告警（呼應練習 3）。把它寫成一個可跑的篩檢器：

```python
# ch23_screen.py — XSW 前兆結構偵測
import lxml.etree as LET
def xsw_screen(xml):
    r = LET.fromstring(xml); issues = []
    for tag in ('Assertion', 'Subject', 'Signature'):
        n = len(r.xpath(f'//{tag}'))
        if n > 1: issues.append(f'{tag} 出現 {n} 次（期望 <=1）')
    ids = r.xpath('//@ID')
    if len(ids) != len(set(ids)): issues.append(f'ID 重複: {ids}')
    for sig in r.xpath('//Signature'):           # Signature 必須是 Assertion 的直接子節點
        p = sig.getparent()
        if p is None or p.tag != 'Assertion':
            issues.append('Signature 父節點非 Assertion（位置異常）')
    return issues or ['OK']
```

對本章三種變體與一份乾淨文件的真實輸出：

```text
套娃(Extensions): ['Assertion 出現 2 次（期望 <=1）', 'Subject 出現 2 次（期望 <=1）']
移動 Signature   : ['Signature 父節點非 Assertion（位置異常）']
ID 重複          : ['Assertion 出現 2 次', "ID 重複: ['_x', '_x']"]
乾淨文件         : ['OK']
```

三條規則各自咬住一類變體：數量咬複製／套娃、ID 唯一性咬 ID 碰撞、Signature 父節點咬「移動 Signature」。四行輸出說明一件事：**沒有單一規則能擋全部 XSW，但三條結構斷言合起來能把常見變體全標紅**。這不是認證決策（那靠後面的修補），而是一道「文件長得不對勁就先攔下來人工看」的被動防線——而且它完全不碰密碼學，只看樹的形狀。

要強調一次這道偵測的定位：**它是「異常告警」，不是「授權依據」。** 不要反過來用它做決策（「沒被標紅就放行」）——練習 4 會讓你親手造一份它抓不到的套娃，證明「沒標紅」不等於「安全」。偵測負責在你來不及改架構時提早發現異常、累積樣本、觸發人工審查；真正讓 XSW 不成立的，仍是下面修補的「驗章與取值綁定同節點」。兩者分工：偵測買時間，綁定根治。
- **驗章節點 vs 取值節點差分**：讓驗章流程吐出「它實際驗章的那個節點的路徑／ID」，讓業務流程吐出「它實際取值的那個節點的路徑／ID」，兩者比對。不一致就是 XSW 命中——這是 [Ch 3](./03-parser-differential-theory.md) 差分測試最直接的落地，也是最可靠的偵測。

**修補（把錯位的空間消滅掉）**：

- **驗章後用「被驗章的那個節點」取值**：這是第一原則。驗章庫驗完，把**它驗的那個節點物件**交給應用，應用只從這個物件取 user——絕不回頭用自己的 XPath 再找一次。沒有「再找一次」，就沒有錯位。
- **schema 驗證**：對文件做嚴格的 XSD schema 驗證，拒絕「多出來的 Assertion」「不該出現的包裝元素」。schema 把「文件長什麼樣」收斂，壓掉大半 XSW 排版空間。
- **唯一 Assertion**：協定層強制「一個 Response 只接受一個 Assertion」，從結構上消除「插入第二個」這條最常見的變體。
- **用成熟函式庫（libxmlsec）**：`xmlsec`／libxmlsec 這類把「驗章」與「取被驗節點」綁成一體的庫，天生讓驗的即用的。別用「通用 XML 庫驗簽章 + 應用自己 XPath 取值」的手搓組合——那是 XSW 的經典配方。
- **驗章與取值綁定同節點**：把前面幾條合起來就是一句話——**驗章和取值必須指向同一個節點物件，且這個綁定由程式結構保證，不是靠兩段程式碼「剛好」用同樣的定位邏輯。**
- **能不用 SAML 就不用**：XSW 是 SAML／XML-DSig 結構性矛盾的產物。新系統優先用 OIDC（OpenID Connect），它用 JWT、結構扁平、沒有「子樹搬家」這種空間——這點 [Ch 24](./24-saml-parser-differential.md) 的修補會展開。

## 本章重點整理

- XSW 的核心不是偽造簽章，而是製造錯位：**驗章 parser 看到的節點 ≠ 業務取值 parser 看到的節點。** 簽章全程有效、無碰撞，密碼學完全正確。
- 實測：同一份含兩個 Assertion 的文件，「抓第一個」取到 admin、「抓帶 Signature 的」取到 alice——驗章驗 alice、應用信 admin 即繞過。
- 錯位的溫床是「驗章庫只回布林、不回節點，應用只好自己再找一次節點」這個斷點。
- 套娃包裝實測：把被簽 Assertion 藏進 `<Extensions>`，「取直接子節點」看不到它、「全樹找 Signature」仍找得到——錯位純靠「驗章搜尋範圍比取值深」，不靠數量或 ID。
- 三條結構斷言（唯一 Assertion／ID 唯一／Signature 父節點是 Assertion）合起來能把常見變體全標紅，是一道只看樹形、不碰密碼學的被動偵測。
- XSW 是「驗的 ≠ 用的」綁定問題的 XML 特例，和 JWT alg 混淆、TOCTOU 同骨架。
- 影響等級：身分偽冒（可登入成任意使用者）。本課只示意分歧形狀，不給可運作繞過文件。
- 修補第一原則：驗章後用「被驗章的那個節點」取值；輔以 schema 驗證、唯一 Assertion、libxmlsec、能不用 SAML 就用 OIDC。

## 自我檢核

- [ ] 能用「驗的節點 ≠ 用的節點」一句話解釋 XSW，並說明它為什麼不需要偽造簽章。
- [ ] 能解釋「驗章庫只回布林」這個斷點如何製造錯位空間。
- [ ] 能說出至少三種 XSW 變體（複製、移動 Signature、套娃）各自製造錯位的方式。
- [ ] 能說明「驗章後用被驗章的那個節點取值」為什麼是根本解。
- [ ] 能把 XSW 和 JWT alg 混淆、TOCTOU 連成同一個「驗的 ≠ 用的」家族。
- [ ] 能設計一個差分偵測：比對「驗章節點」與「取值節點」的路徑／ID。
- [ ] 能解釋為什麼「驗章用 `//`、取值用 `/`」這個軸的差異就足以讓套娃包裝成立。
- [ ] 能寫出一個三條結構斷言的篩檢器，並說明每條各擋哪一類變體。

## 延伸閱讀

### 論文

- **[On Breaking SAML: Be Whoever You Want to Be](https://www.usenix.org/system/files/conference/usenixsecurity12/sec12-final91.pdf)** — Somorovsky、Mayer、Schwenk 等（USENIX Security 2012）
  - **核心貢獻**：XSW 的奠基論文，系統分類了各種 wrapping 變體，並實測攻破 11 個 SAML 框架中的大多數。「signature wrapping」這個詞就出自這裡。
  - **讀哪裡**：Section 3（攻擊分類與圖示）是精華，每種變體都有結構圖——對照本章的「錯位形狀」看；Section 5 的 countermeasure 對應本章修補。
  - **和本章的關聯**：本章的 XPath 示意是這篇攻擊圖的最小可跑版；它的 countermeasure 分析是修補小節的理論依據。
  - **前提知識**：本章 + [Ch 22](./22-xml-canonicalization.md) 的 C14N。

### 部落格 / 工具

- **[SAML Raider（GitHub）](https://github.com/Compass-Security/SAML-Raider)**
  - **這篇說什麼**：Burp 擴充，把 XSW 的各種變體做成按鈕，也能做結構檢查——偵測小節點名的工具。
  - **讀哪裡**：README 的 XSW attack 列表，對照論文的變體編號；看它「檢查」而非只「攻擊」的那些功能，那是藍隊視角。
  - **為什麼值得讀**：它讓你看到 XSW 變體的具體長相（在授權測試環境下），好寫出對應的偵測規則。

- **[Your SAML road trip（Cloudflare / 類似 SAML 安全導覽文）](https://portswigger.net/web-security/saml)**
  - **這篇說什麼**：從防禦視角整理 SAML 的常見錯誤與 XSW。
  - **讀哪裡**：signature wrapping 與 comment injection 兩節，後者直接接 [Ch 24](./24-saml-parser-differential.md)。
  - **為什麼值得讀**：把本章的機制放回完整 SAML 流程，補上「SP／IdP 角色」的脈絡。

- **[OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html)**
  - **這份說什麼**：從防禦視角把 SAML 的 must-do 列成清單，含 XSW 的對策（驗章後綁定節點、schema 驗證、唯一 Assertion）。
  - **讀哪裡**：「XML Signature Wrapping」與「Validate …」相關條目，逐條對照本章修補小節——它是把本章修補推廣到你實際用的語言／框架的檢查表。
  - **前提知識**：本章 + [Ch 22](./22-xml-canonicalization.md) 的 C14N；它假設你已懂「為什麼」，只給「做什麼」。

### 官方文件

- **[SAML V2.0 Security and Privacy Considerations（OASIS）](https://docs.oasis-open.org/security/saml/v2.0/saml-sec-consider-2.0-os.pdf)**
  - **讀哪裡**：signature 與 XML wrapping 相關的 consideration 條目——官方其實早就點名這個風險。
  - **和本章的關聯**：修補小節「schema 驗證、唯一 Assertion」的官方依據。

本章看到「同一份文件、兩個節點」的分歧。下一章把它接到一個真實的公開案例：不是移動節點，而是**兩個 XML parser 對『同一個節點的文字內容』讀出不同的值**——libxml2 與其他實作的 round-trip 分歧如何繞過 SAML 驗證，以及官方怎麼修。

→ [Ch 24 SAML 實戰：parser differential 繞過驗證](./24-saml-parser-differential.md)
