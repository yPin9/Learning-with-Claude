# Ch 27 — Sanitizer 的世界觀 vs 瀏覽器的世界觀

> **目標**：搞懂一個 HTML sanitizer 判定「這段安全」時，它到底是站在哪一套解析規則上判的；為什麼「在字串層淨化」和「在 DOM 層淨化」各有不同的盲點；並學會用「把 sanitizer 的輸出丟回瀏覽器用的 parser 重新解析、比對」這個差分手法，親手量出你的淨化器和瀏覽器之間的縫。收在一套可以放進 CI 的 sanitizer 測法。

> **環境**：Node.js v22.4.1 + `dompurify` 3.5.2 + `jsdom` 24 + `parse5`；另用 Python 3.13 的 `bleach` 6.4.0 當第二個 sanitizer 對照。實測於 Windows ACP 950 主機。

## 為什麼需要這個？

[Ch 26](./26-html-tolerant-parsing.md) 建立了一個事實：瀏覽器拿到一段 HTML，會依一套龐大的容錯演算法把它改寫成一棵確定的樹。現在問一個要命的問題——**你的 sanitizer 判「這段安全」時，它是依哪一套規則判的？**

答案往往不是「瀏覽器那套」。有的 sanitizer 根本不建樹，用正則在字串上找壞東西；有的建樹，但用的是自己（或某個 library）的解析器，不是瀏覽器的。無論哪種，只要它的世界觀和瀏覽器的世界觀有一絲不同，就會出現這個致命組合：**sanitizer 說「這棵樹乾淨」，瀏覽器卻建出另一棵含有可執行節點的樹。**

這一章要做的事，正是 [Ch 3](./03-parser-differential-theory.md) 差分測試在 HTML 上的直接應用：拿 sanitizer 當一個 parser、拿瀏覽器（用 `parse5` 當可信代理）當另一個 parser，同一段輸入餵進去，比對它們「對淨化後的字串」是否建出同一棵樹。分歧，就是你的防護漏洞候選。

## 先建立直覺

把 sanitizer 和瀏覽器想成兩個看同一份文件的人，但一個只讀字面、一個會「腦補結構」。

```text
   同一段 HTML 字串
         │
    ┌────┴─────────────────────┐
    ▼                           ▼
 Sanitizer 的世界觀          瀏覽器的世界觀
 「我看這串字，              「我把這串字建成一棵樹，
   找出我認得的壞東西，       補全、搬移、切換命名空間，
   刪掉／轉義它」             然後渲染並執行事件處理器」
    │                           │
    ▼                           ▼
 它認為的「乾淨字串」    ≠    它實際建出的「危險樹」
                              （若兩套世界觀不一致）
```

關鍵在：**sanitizer 的輸出是一串字串，但使用者的瀏覽器會把那串字串再解析一次。** 如果 sanitizer 的解析世界觀和瀏覽器的不同，那串「在 sanitizer 眼裡乾淨」的字串，可能在瀏覽器眼裡長出新東西。防禦的核心問題因此變成：**sanitizer 的輸出，是不是瀏覽器重新解析後的「不動點」？** 若不是，那個差額就是攻擊面。

> 如果你對「兩個 parser 對同一字串建出不同樹」還沒直覺，回看 [Ch 26](./26-html-tolerant-parsing.md) 的「同一片段，不同 context，不同的樹」。本章把那個分歧放到「sanitizer vs 瀏覽器」這一對上。

## 核心概念：字串層 vs DOM 層，兩種世界觀

sanitizer 大致分兩派，世界觀截然不同。

### 字串層（regex/string-based）：最危險的一派

字串層 sanitizer 不建樹，直接在字串上用正則找壞東西。這是「土法煉鋼」最常見的形式，也是最容易出事的。我們寫一個典型的字串層淨化器——拿掉 `<script>` 標籤、拿掉 `on*` 事件屬性——再把「它淨化後的字串」交給 `parse5`（瀏覽器真相）去看實際會建出哪些元素與屬性：

```javascript
// ch27_naive.mjs
import { parseFragment } from 'parse5';

// 「字串層」淨化器：用正則拿掉 <script> 與 on* 屬性（真實世界常見的錯誤做法）
function naiveSanitize(h){
  return h.replace(/<\s*script[^>]*>[\s\S]*?<\s*\/\s*script\s*>/gi,'')
          .replace(/\son\w+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi,'');
}

// 「DOM 層」的瀏覽器真相：parse5 重建樹後有哪些元素與屬性
function browserTree(h){
  const frag = parseFragment(h);
  const found = [];
  (function walk(n){
    if (n.tagName){
      const attrs = (n.attrs||[]).map(a => a.name).join(',');
      found.push(n.tagName + (attrs ? ('['+attrs+']') : ''));
    }
    (n.childNodes||[]).forEach(walk);
  })(frag);
  return found;
}

for (const h of [
  '<img src=x onerror=alert(1)>',
  '<scr<script>ipt>alert(1)</script>',
  '<svg><script>alert(1)</script></svg>',
  '<img/src/onerror=alert(1)>',
]){
  const n = naiveSanitize(h);
  console.log('原始       : ' + h);
  console.log('正則淨化後 : ' + n);
  console.log('瀏覽器對「淨化後字串」實際建出的元素: ' + JSON.stringify(browserTree(n)));
  console.log('');
}
```

真實輸出：

```text
原始       : <img src=x onerror=alert(1)>
正則淨化後 : <img src=x>
瀏覽器對「淨化後字串」實際建出的元素: ["img[src]"]

原始       : <scr<script>ipt>alert(1)</script>
正則淨化後 : <scr
瀏覽器對「淨化後字串」實際建出的元素: []

原始       : <svg><script>alert(1)</script></svg>
正則淨化後 : <svg></svg>
瀏覽器對「淨化後字串」實際建出的元素: ["svg"]

原始       : <img/src/onerror=alert(1)>
正則淨化後 : <img/src/onerror=alert(1)>
瀏覽器對「淨化後字串」實際建出的元素: ["img[src,onerror]"]
```

前三行看起來這個正則淨化器「好像有用」——`onerror` 被拿掉、`<script>` 被清掉。但**第四行是整章的靈魂**：

- 輸入 `<img/src/onerror=alert(1)>`，正則淨化器**原封不動放行**，因為它的正則 `\son\w+=` 要求 `on` 前面是**空白字元**（`\s`），而這裡 `on` 前面是 `/`。
- 但瀏覽器（[Ch 26](./26-html-tolerant-parsing.md) 的屬性正規化）把 `/` 當屬性分隔符，建出的 `img` 帶著一個活生生的 `onerror` 屬性——`["img[src,onerror]"]`。

這就是兩套世界觀的分歧：**字串層淨化器的「屬性邊界」是「空白」，瀏覽器的「屬性邊界」包含 `/`。** 淨化器根本沒看到那個 `onerror` 是一個屬性，因為它沒有「屬性」這個概念——它只有字串和正則。一切「它以為安全」的判斷，都建立在一個和瀏覽器不同的解析模型上。這不是「正則寫得不夠好」能補救的——你永遠在追一個你沒有實作的狀態機（整個 HTML5 tree construction），追不完。

### DOM 層（parse-based）：建樹後走訪

正確的做法是建樹：用一個 HTML parser 把輸入解析成 DOM 樹，走訪每個節點，依白名單刪掉不許的元素與屬性，再把乾淨的樹序列化回字串。DOMPurify 就是這一派的代表。它的世界觀和瀏覽器接近得多——因為它直接用瀏覽器（或 jsdom）的 DOM API 來建樹。

```javascript
// ch27_sanbrowser.mjs
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
import { parseFragment, serialize } from 'parse5';
const w = new JSDOM('').window;
const DP = createDOMPurify(w);
const rt = (h) => serialize(parseFragment(h));   // 「瀏覽器重解析」的代理

function check(label, html, cfg){
  const clean = DP.sanitize(html, cfg || {});
  const reparsed = rt(clean);
  console.log('=== ' + label + ' ===');
  console.log('  原始輸入 : ' + html);
  console.log('  淨化輸出 : ' + clean);
  console.log('  重解析後 : ' + reparsed);
  console.log('  不動點?  : ' + (clean === reparsed
     ? '是（淨化輸出就是瀏覽器會建的樹）'
     : '否 ★ 淨化輸出被瀏覽器重解析成別的東西'));
  console.log('');
}

check('乾淨', '<b>hello</b>');
check('典型 XSS 向量', '<img src=x onerror=alert(1)>');
check('交錯標籤', '<b>x<i>y</b>z</i>');
check('svg+style 命名空間', '<svg><style><img src=x onerror=alert(1)></style></svg>');
```

真實輸出（DOMPurify 3.5.2）：

```text
=== 乾淨 ===
  原始輸入 : <b>hello</b>
  淨化輸出 : <b>hello</b>
  重解析後 : <b>hello</b>
  不動點?  : 是（淨化輸出就是瀏覽器會建的樹）

=== 典型 XSS 向量 ===
  原始輸入 : <img src=x onerror=alert(1)>
  淨化輸出 : <img src="x">
  重解析後 : <img src="x">
  不動點?  : 是（淨化輸出就是瀏覽器會建的樹）

=== 交錯標籤 ===
  原始輸入 : <b>x<i>y</b>z</i>
  淨化輸出 : <b>x<i>y</i></b><i>z</i>
  重解析後 : <b>x<i>y</i></b><i>z</i>
  不動點?  : 是（淨化輸出就是瀏覽器會建的樹）

=== svg+style 命名空間 ===
  原始輸入 : <svg><style><img src=x onerror=alert(1)></style></svg>
  淨化輸出 : <svg><style></style></svg><img src="x">
  重解析後 : <svg><style></style></svg><img src="x">
  不動點?  : 是（淨化輸出就是瀏覽器會建的樹）
```

四個案例，DOMPurify 的輸出全是不動點——`onerror` 被拿掉、交錯標籤補成和瀏覽器一致的形狀、svg 裡的 `<img>` 被 foster 出來但 `onerror` 已清除。注意第三個：DOMPurify 輸出的 `<b>x<i>y</i></b><i>z</i>` 正是 [Ch 26](./26-html-tolerant-parsing.md) 看到的瀏覽器補全結果——因為 DOMPurify 建樹用的就是同一套演算法。這就是 DOM 層淨化的優勢：**它的世界觀和瀏覽器幾乎重合，所以它的輸出傾向於是瀏覽器的不動點。**

但「傾向於」不是「保證」。DOM 層的盲點在別處：序列化後若被放進不同 context 再解析（[Ch 28](./28-mutation-xss.md)）、或命名空間在序列化時遺失、或你把它設定得太寬（[Ch 30](./30-dompurify-bypass-defense.md)）。所以差分測試不是「DOMPurify 就不用測了」——而是「正因為它的縫很窄，你更需要用差分精準地量那條縫在哪」。

## 底層機制：淨化發生在哪個「解析狀態」上

把兩派的盲點講到底，核心是一句話：**淨化動作發生在某一個特定的解析狀態上，而那個狀態不一定是瀏覽器最終渲染時所在的狀態。**

```text
   字串層淨化器                     DOM 層淨化器
   ──────────                       ──────────
   解析狀態：無（它沒建樹）         解析狀態：它自己 parser 建的樹
   淨化在：字串比對                 淨化在：走訪那棵樹、刪節點
   盲點：和「任何建樹的 parser」     盲點：序列化 → 瀏覽器重解析時，
         都分歧（它沒有樹的概念）         若 context/命名空間變了，樹就變了
         │                                │
         ▼                                ▼
   瀏覽器拿到輸出字串，               瀏覽器拿到輸出字串，
   用完整的 tree construction         用完整的 tree construction
   建樹 → 幾乎必然和字串層不同         建樹 → 多數時候一致，邊角仍可能不同
```

字串層的問題是**根本性的**：HTML 的合法性與結構由一台龐大狀態機定義，你用正則永遠只能近似它的某個子集，近似的縫隙就是繞過。DOM 層的問題是**邊界性的**：它和瀏覽器用同一套建樹演算法，所以大面積一致，但「序列化成字串、再在某個新 context 下重新建樹」這個往返，可能讓樹在往返中變異——這正是 [Ch 28](./28-mutation-xss.md) 的不動點問題。

這也解釋了為什麼 sanitizer 的安全性和它用的 parser 版本綁得很死：瀏覽器的解析演算法會演進（新增 foreign content integration point、改 adoption agency 細節），sanitizer 若沒跟上，它建樹的世界觀就和新版瀏覽器岔開——[Ch 30](./30-dompurify-bypass-defense.md) 會看到 DOMPurify 的繞過史很多就是這樣冒出來的。

## 進一步：第二個 sanitizer 的對照——bleach 的保守世界觀

同樣的差分手法套到 Python 的 `bleach`（底層用 `html5lib`），會看到一個不同的世界觀取向：

```python
import bleach
for c in ['<img src=x onerror=alert(1)>', '<b>x<i>y</b>z</i>',
          '<svg><style><img src=x onerror=alert(1)></style></svg>',
          '<a href="javascript:alert(1)">x</a>']:
    print('原始  :', c)
    print('bleach:', bleach.clean(c))
    print()
```

真實輸出（bleach 6.4.0）：

```text
原始  : <img src=x onerror=alert(1)>
bleach: &lt;img src=x onerror=alert(1)&gt;

原始  : <b>x<i>y</b>z</i>
bleach: <b>x<i>y</i></b><i>z</i>

原始  : <svg><style><img src=x onerror=alert(1)></style></svg>
bleach: &lt;svg&gt;&lt;style&gt;&lt;img src=x onerror=alert(1)&gt;&lt;/style&gt;&lt;/svg&gt;

原始  : <a href="javascript:alert(1)">x</a>
bleach: <a>x</a>
```

對比 DOMPurify 很有啟發：bleach 的預設白名單**不含 `img`、`svg`、`style`**，所以它不是「刪掉危險部分」，而是把整個不認得的標籤**轉義成可見文字**（`&lt;img...&gt;`）。這是另一種世界觀——「白名單以外的一律轉義，不嘗試修復」。轉義後的字串在瀏覽器裡就是純文字，天然是不動點（不會再長出元素）。代價是：你要的 `<img>`、`<svg>` 也顯示不出來，得自己把白名單放寬——而每放寬一項，你就引入一個「這項在瀏覽器重解析下安全嗎」的新問題。

這帶出一個防禦原則：**「預設轉義、白名單極小」的世界觀比「盡量修復、黑名單刪除」的世界觀安全**，因為前者的不動點性質來自「輸出裡根本沒有活元素」，後者的不動點性質來自「我修得和瀏覽器一樣準」——前者的保證強得多。bleach 的保守和 DOMPurify 的「修復但精準」是兩種合理但不同的取捨。

## 對比與取捨

| 淨化取向 | 世界觀 | 和瀏覽器的分歧 | 盲點 | 測法 |
|---|---|---|---|---|
| 字串層（正則） | 沒有樹，只有字串 | 和任何 parser 都分歧 | 根本性：追不完 HTML 狀態機 | 一測就爆（本章 `/onerror`） |
| DOM 層・修復（DOMPurify） | 用瀏覽器 DOM API 建樹 | 很小，集中在往返邊界 | 邊界性：序列化/重解析/設定過寬 | 差分（輸出 → 重解析 → 比對） |
| DOM 層・保守轉義（bleach 預設） | 建樹 + 白名單外轉義 | 更小（輸出無活元素） | 白名單放寬時逐項引入風險 | 差分 + 白名單審查 |

讀這張表的重點：**不要用字串層淨化器。** 它的分歧是根本性的，不是調參數能補的。該用成熟的 DOM 層淨化器，並用差分測試量它那條窄縫。

## 踩雷集錦

1. **以為「正則拿掉 `<script>` 和 `on*` 就安全了」**：本章第四個案例證明，瀏覽器對「屬性邊界」「標籤邊界」的認定和你的正則不同。字串層淨化器的分歧是結構性的、追不完的。

2. **以為「DOMPurify 很強所以不用測」**：強的意思是縫很窄，不是沒縫。窄縫更需要精準的差分測試來定位——尤其當你改了設定、或把它的輸出再做二次處理時。

3. **忘記「sanitizer 的輸出會被瀏覽器再解析一次」**：淨化的終點不是「產出乾淨字串」，是「那串字串在瀏覽器重解析後仍乾淨」。少了「重解析後」這個條件，你驗的是半套。

4. **用和瀏覽器不同的 parser 建樹**：若 sanitizer 建樹用的 library 和瀏覽器的 tree construction 有出入（例如對 foreign content、對註解的處理不同），分歧就從那裡來。這正是 [Ch 29](./29-case-joplin-xmind.md) Joplin 案例的根因類型。

5. **把「白名單放寬」當免費**：bleach 每放寬一個標籤、DOMPurify 每 `ADD_TAGS`/`ADD_ATTR` 一項，你都在引入一個「這項在瀏覽器重解析下安全嗎」的新假設（[Ch 30](./30-dompurify-bypass-defense.md)）。放寬要逐項過差分測試。

## 進階：為什麼成熟 sanitizer 會「內部先重解析一次」

DOMPurify 有一個值得學的防禦設計：它在某些模式下會把淨化結果**自己重新解析、再淨化一次**，直到穩定為止——這等於是把本章的「不動點檢查」內建進去。它還有 `SAFE_FOR_TEMPLATES`、`FORBID_CONTENTS` 等選項處理「輸出被放進模板引擎二次處理」的情境。這背後的洞見正是本章的核心：**一次淨化不夠，因為淨化輸出會被再解析；要嘛淨化到不動點，要嘛確保輸出不會被二次解析。**

```javascript
// 把「不動點檢查」做成可重複的斷言：淨化後丟回 parser，應與淨化輸出相等
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
import { parseFragment, serialize } from 'parse5';
const DP = createDOMPurify(new JSDOM('').window);

function assertFixedPoint(payload, cfg={}){
  const clean = DP.sanitize(payload, cfg);
  const reparsed = serialize(parseFragment(clean));
  if (clean !== reparsed){
    throw new Error('非不動點！\n  淨化: '+clean+'\n  重解析: '+reparsed);
  }
  return clean;
}
```

這個 `assertFixedPoint` 就是你放進 CI 的 sanitizer 單元測試原型：對一組向量，斷言「淨化輸出 == 瀏覽器重解析淨化輸出」。[練習 E](./practice-e-mxss-differ-harness.md) 會把它養成完整的 harness，加上「有沒有冒出可執行節點」「語意有沒有和淨化前不符」等更強的判準。

## 動手練習

1. **重跑字串層 vs 瀏覽器那組**，自己再加三個繞過字串層正則的向量：大小寫混寫（`<IMG ONERROR=x>`）、tab/換行當分隔（`<img\tonerror=x>`）、HTML 實體（`&#111;nerror`）。看瀏覽器建出的樹裡 `onerror` 還在不在。每多一個，你就多懂一分「為什麼追不完」。

2. **對 DOMPurify 的四個案例，把 `check` 改成也印出 `browserTree`**（本章第一個實驗的走訪函式），確認淨化輸出的樹裡「真的沒有」事件屬性或 script 節點，而不只是字串看起來乾淨。

3. **拿 bleach 和 DOMPurify 跑同一組 10 個向量，做一張對照表**：各自輸出什麼、是不是不動點、保留了哪些你想要的標籤。寫三句話總結兩者世界觀的差異，以及你的場景該選哪個。

## 本章重點整理

- sanitizer 判「安全」是站在它自己的解析世界觀上判的；瀏覽器用另一套。兩套不一致，就有「淨化說乾淨、瀏覽器建出危險樹」的縫。
- 字串層淨化（正則）的分歧是**根本性**的：它沒有「樹」的概念，追不完 HTML 狀態機。本章 `<img/src/onerror=x>` 的 `/` 分隔符繞過是鐵證。別用字串層淨化器。
- DOM 層淨化（DOMPurify）的世界觀和瀏覽器幾乎重合，分歧很**窄**，集中在序列化/重解析/設定過寬的邊界。
- 核心防禦問題：**sanitizer 的輸出是不是瀏覽器重解析後的不動點？** 不是的話，差額就是攻擊面。
- 測法：把淨化輸出丟回瀏覽器用的 parser 重解析、比對（`assertFixedPoint`）——這是放進 CI 的 sanitizer 測試原型。
- 「預設轉義、白名單極小」（bleach 預設）的保證比「盡量修復」強，因為輸出根本沒有活元素。

## 自我檢核

- [ ] 能解釋「sanitizer 的世界觀」具體指什麼，以及它為什麼不一定等於瀏覽器的。
- [ ] 能說清楚字串層淨化的分歧為什麼是根本性的、不是調正則能補的。
- [ ] 能用 `<img/src/onerror=x>` 解釋「屬性邊界」在兩套世界觀下的不同。
- [ ] 能解釋為什麼 DOMPurify 的輸出傾向於是瀏覽器的不動點，以及它的盲點在哪。
- [ ] 能寫出「淨化 → 重解析 → 比對」的差分斷言，並說明它驗證了什麼。
- [ ] 能比較 bleach 的保守世界觀與 DOMPurify 的修復世界觀的取捨。

## 延伸閱讀

### 工具文件

- **[DOMPurify README 與安全設計說明](https://github.com/cure53/DOMPurify)**
  - **讀哪裡**：「How does it work」段落——它如何用 DOM API 建樹、走訪、再序列化；以及它對「重複淨化至穩定」的處理。
  - **和本章的關聯**：本章「DOM 層世界觀」與「內部重解析」兩節的實物對照。

- **[bleach 文件（含 deprecation 說明）](https://bleach.readthedocs.io/)**
  - **讀哪裡**：`clean()` 的白名單機制與「escape vs strip」行為；注意 bleach 官方已標記進入維護模式，選用前讀一下現況。
  - **和本章的關聯**：本章「保守轉義世界觀」的來源。

### 部落格 / 研究

- **[XSS in service workers / mXSS 綜述](https://research.securitum.com/the-curious-case-of-copy-paste/)** — Michał Bentkowski（Securitum）
  - **這篇說什麼**：反覆示範「淨化後的字串被瀏覽器重解析後變異」，正是本章「不動點」問題的實證。
  - **讀哪裡**：innerHTML 往返那幾段。
  - **為什麼值得讀**：把本章抽象的「兩套世界觀」落到一連串真實繞過上。

### 官方文件 / Spec

- **[WHATWG HTML Standard — serializing/parsing 往返](https://html.spec.whatwg.org/multipage/parsing.html#serialising-html-fragments)**
  - **讀哪裡**：fragment serialization 演算法——理解「序列化」本身也是一套有損的規則，才懂為什麼往返不一定回到原點。
  - **和本章的關聯**：本章「淨化輸出會被重解析」與 [Ch 28](./28-mutation-xss.md) 不動點問題的 spec 依據。

你已經會量「sanitizer 和瀏覽器的縫」了。下一章把這條縫形式化成「不動點問題」，看它為什麼在數學上不可能單靠一次淨化根除，以及正確的修補順序。

→ [Ch 28 Mutation XSS：解析序列化的不動點問題](./28-mutation-xss.md)
