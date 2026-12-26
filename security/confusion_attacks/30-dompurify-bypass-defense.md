# Ch 30 — DOMPurify 繞過史與防禦

> **目標**：不把 DOMPurify 的繞過史當成一串獨立的「又一個 bug」，而是看出它們背後的**共同模式**——為什麼繞過會一再出現？並據此給出一份可操作的 sanitizer 安全設定 checklist：版本跟進、hooks、最小允許清單、CSP 作為縱深、輸出不再被二次解析。用 DOMPurify 實測一組「設定過寬 vs 收緊」的對照貼真實輸出，收在那份 checklist。

> **環境**：Node.js v22.4.1 + `dompurify` 3.5.2 + `jsdom` 24。實測於 Windows ACP 950 主機。

## 為什麼需要這個？

[Ch 29](./29-case-joplin-xmind.md) 看了兩個「沒用 DOMPurify、或用得不對」的案例。但 DOMPurify 自己也有一段繞過史——它是目前最成熟、審查最多的前端 HTML 淨化器，卻仍不時冒出新的繞過。新手看到這段歷史容易得出錯誤結論：「連 DOMPurify 都會被繞過，那是不是不該信任它？」

這個結論是反的。正確的問題是：**為什麼繞過會一再出現，而每次都很快被修？** 答案揭示了 mXSS 防禦的本質——DOMPurify 的世界觀必須追著「瀏覽器的解析行為」跑，而瀏覽器行為會變；再加上使用者可以把它設定得過寬。看懂這個模式，你就不會每出一個繞過就恐慌，而是知道該怎麼配置、怎麼縱深防禦、怎麼在新繞過出現時最快收斂。這一章把繞過史抽象成模式，再落成 checklist。

## 先建立直覺

把 DOMPurify 想成一道「照著瀏覽器規格打造的濾網」。它的濾孔形狀，是依「瀏覽器會怎麼解析 HTML」量身訂做的。問題是：

```text
   瀏覽器的解析行為（會移動的目標）
        │  新增 foreign content 規則、改 adoption agency、
        │  新的命名空間切換、新的瀏覽器怪癖……
        ▼
   DOMPurify 的濾網（追著目標調整）
        │  每次瀏覽器行為變，濾網就可能出現一個新的對不齊的孔
        ▼
   ＋ 使用者的設定（可能自己把孔挖大）
        ADD_TAGS / ADD_ATTR / 放寬 URI 規則 / 關掉 hooks
```

兩個力量讓繞過一再出現：**(1) 目標會動**——瀏覽器解析行為演進，DOMPurify 的世界觀要跟上，跟上之前的空窗就是繞過；**(2) 孔會被挖大**——使用者為了功能把允許清單放寬，親手製造孔。第一種是 DOMPurify 團隊的工作（你的工作是跟進版本），第二種完全是你的責任（也是你最該管的）。

> 如果「DOMPurify 的世界觀 vs 瀏覽器的世界觀」對你還不具體，回看 [Ch 27](./27-sanitizer-vs-browser.md)。本章是那一章在「世界觀會隨時間錯位」這個時間維度上的延伸。

## 核心概念：繞過史的三種模式

把歷年 DOMPurify 繞過歸類，幾乎都落在三種模式裡。

### 模式一：新的解析邊界 / 瀏覽器行為改變

最經典的一類。瀏覽器對 foreign content（svg/math）、命名空間切換、mutation 行為引入新規則或既有怪癖被重新發現，DOMPurify 的建樹/走訪在那個新邊界上和瀏覽器對不齊，於是某個向量能讓淨化後的內容在瀏覽器重解析時變異出活節點——這就是 [Ch 28](./28-mutation-xss.md) 的不動點失敗長在 DOMPurify 身上。歷史上多個 DOMPurify 繞過都形如「`<math>`/`<svg>` + `<style>`/`<mglyph>`/`annotation-xml` 的巢狀組合」，核心都是命名空間在往返中的處理邊界。

**防禦責任歸屬**：DOMPurify 團隊（修 library）+ 你（跟進版本）。

### 模式二：設定過寬（ALLOW 不該 ALLOW 的）

這一類**不是 DOMPurify 的 bug，是使用者的設定 bug**。為了讓某個功能動（想保留 `<svg>`、想保留某個屬性、想放寬 URI），使用者用 `ADD_TAGS`/`ADD_ATTR`/`ALLOWED_URI_REGEXP` 把允許清單放寬，親手把危險的東西放回來。這是實務上**最常見**的「繞過」——嚴格說它根本不是繞過，是你關掉了防護。

**防禦責任歸屬**：完全是你。這也是本章 checklist 的重點。

### 模式三：輸出被二次解析 / 二次處理

DOMPurify 淨化出一串乾淨字串，但你的程式之後把它交給模板引擎、Angular/Vue 的 binding、或再做一次字串拼接後 `innerHTML`——第二次處理用了和 DOMPurify 不同的規則，把安全字串重新變危險。DOMPurify 有 `SAFE_FOR_TEMPLATES` 等選項處理部分情境，但根因是 [Ch 28](./28-mutation-xss.md) 的「不要讓輸出跨越第二次解析邊界」。

**防禦責任歸屬**：你（架構設計）。

## 底層機制：用設定對照看「孔是誰挖的」

把模式二（設定過寬）實測出來，你會對「DOMPurify 核心有多硬、孔多半是自己挖的」有體感。拿同一組 payload，在「預設」與兩種「過寬」設定下各淨化一次：

```javascript
// ch30.mjs
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
const DP = createDOMPurify(new JSDOM('').window);

const payloads = {
  'onerror img':          '<img src=x onerror=alert(1)>',
  'a href javascript:':   '<a href="javascript:alert(1)">x</a>',
  'svg+style namespace':  '<svg><style><a id="</style><img src=x onerror=alert(1)>">',
  'mglyph/mtext 經典向量': '<form><math><mtext></form><form><mglyph><style></math><img src onerror=alert(1)>',
};
const configs = {
  '預設（安全）': {},
  '過寬: ADD_ATTR onerror': { ADD_ATTR:['onerror'] },
  '過寬: svg/mathml profile': { USE_PROFILES:{html:true,svg:true,svgFilters:true,mathMl:true} },
};
for (const [cname, cfg] of Object.entries(configs)){
  console.log('######## 設定: ' + cname + ' ' + JSON.stringify(cfg));
  for (const [pname, p] of Object.entries(payloads)){
    const out = DP.sanitize(p, cfg);
    const danger = /onerror|javascript:|<script/i.test(out);
    console.log('  [' + (danger?'危險!':'ok  ') + '] ' + pname + '  ->  ' + out);
  }
  console.log('');
}
```

真實輸出（DOMPurify 3.5.2）：

```text
######## 設定: 預設（安全） {}
  [ok  ] onerror img  ->  <img src="x">
  [ok  ] a href javascript:  ->  <a>x</a>
  [ok  ] svg+style namespace  ->  <svg><style><a></a></style></svg>
  [ok  ] mglyph/mtext 經典向量  ->  <form><math><mtext><form></form></mtext></math></form>

######## 設定: 過寬: ADD_ATTR onerror {"ADD_ATTR":["onerror"]}
  [危險!] onerror img  ->  <img src="x" onerror="alert(1)">
  [ok  ] a href javascript:  ->  <a>x</a>
  [ok  ] svg+style namespace  ->  <svg><style><a></a></style></svg>
  [ok  ] mglyph/mtext 經典向量  ->  <form><math><mtext><form></form></mtext></math></form>

######## 設定: 過寬: svg/mathml profile {"USE_PROFILES":{"html":true,"svg":true,"svgFilters":true,"mathMl":true}}
  [ok  ] onerror img  ->  <img src="x">
  [ok  ] a href javascript:  ->  <a>x</a>
  [ok  ] svg+style namespace  ->  <svg><style><a></a></style></svg>
  [ok  ] mglyph/mtext 經典向量  ->  <form><math><mtext><form></form></mtext></math></form>
```

這三組輸出是本章最重要的證據，逐塊讀：

- **預設設定**：四個 payload 全部被安全處理。連 mXSS 教科書級的 `<form><math><mtext></form>...<mglyph><style></math><img src onerror>` 經典向量，都被收斂成惰性結構（`onerror` 清除、結構壓平）。**DOMPurify 3.5.2 的核心對這些歷史向量是硬的。**
- **過寬：`ADD_ATTR:['onerror']`**：唯一變危險的一格是第一個——你明確把 `onerror` 加回允許屬性，於是 `<img src="x" onerror="alert(1)">` 原封輸出。**這不是 DOMPurify 漏了，是你叫它放行的。** 這就是模式二最赤裸的形狀。
- **過寬：開 svg/mathMl profile**：即使把 SVG、MathML、SVG filters 全開，四個 payload 仍然安全——因為 `USE_PROFILES` 只是放寬「哪些命名空間的標籤允許存在」，DOMPurify 仍會清除事件屬性與危險結構。這說明「放寬」也有分寸：放寬標籤命名空間 ≠ 放行事件處理器。真正致命的是直接把危險**屬性/協定**加回白名單（上一格）。

結論很清楚：**今天你會被「繞過」，絕大多數是因為你把孔挖大了（模式二），不是 DOMPurify 核心漏了（模式一）。** 模式一是真實存在但少見、且修得很快的；模式二天天發生、且完全在你控制內。

## 進一步：hooks 作為精準控制點

當你確實需要放寬某個功能（例如允許特定的 `class`、允許某些 `data-*`），正確做法不是粗暴地 `ADD_ATTR` 全開，而是用 **hooks** 做精準、逐節點的判斷。DOMPurify 提供 `uponSanitizeElement`、`uponSanitizeAttribute`、`afterSanitizeAttributes` 等掛勾，讓你在走訪每個節點/屬性時插入自訂邏輯：

```javascript
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
const DP = createDOMPurify(new JSDOM('').window);

// 只允許 class 值在白名單內，而不是「allow class 全開」
const ALLOWED_CLASSES = new Set(['note', 'warning', 'highlight']);
DP.addHook('afterSanitizeAttributes', (node) => {
  if (node.hasAttribute && node.hasAttribute('class')) {
    const kept = node.getAttribute('class').split(/\s+/).filter(c => ALLOWED_CLASSES.has(c));
    if (kept.length) node.setAttribute('class', kept.join(' '));
    else node.removeAttribute('class');
  }
});
console.log(DP.sanitize('<p class="note evil-injected">hi</p>', { ADD_ATTR:['class'] }));
```

真實輸出（DOMPurify 3.5.2）：

```text
<p class="note">hi</p>
```

`evil-injected` 被剝掉，只留白名單內的 `note`——hook 把「放寬」從「全開」收斂成「白名單內才留」。hooks 的威力也是風險——寫錯一個 hook（例如用字串比對判危險、或在 hook 裡重新插入未淨化內容）會自己開洞。hooks 要像寫安全檢查一樣謹慎，並納入差分測試。

hooks 的價值：把「我需要這個功能」從「把整類東西放行」收斂成「只放行我明確允許的那幾個值」。這是 [Ch 39](./39-defense-strict-parsing.md) 「嚴格、白名單、拒絕歧義」原則在 DOMPurify 設定上的具體落地。

## 進一步：三個對應模式的設定旋鈕

除了 `ADD_*`（挖孔）與 hooks（精準收斂），還有三個設定旋鈕直接對應三種模式，值得實測看清各自做什麼、別做什麼：

```javascript
// ch30_knobs.mjs
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
const DP = createDOMPurify(new JSDOM('').window);

// 模式三：SAFE_FOR_TEMPLATES 中和模板插值語法
const tpl = '<b>{{constructor.constructor(\'alert(1)\')()}}</b>';
console.log('SAFE_FOR_TEMPLATES 關 : ' + DP.sanitize(tpl));
console.log('SAFE_FOR_TEMPLATES 開 : ' + DP.sanitize(tpl, {SAFE_FOR_TEMPLATES:true}));

// 模式二：ALLOWED_URI_REGEXP 放寬協定（自己挖孔）
const uri = '<a href="custom:do-danger">x</a>';
console.log('URI 預設(擋未知協定) : ' + DP.sanitize(uri));
console.log('URI 放寬允許 custom  : ' + DP.sanitize(uri, {ALLOWED_URI_REGEXP:/^(?:custom|https?):/i}));

// 切斷二次解析：RETURN_DOM_FRAGMENT 直接交 DOM 節點，不回字串
const frag = DP.sanitize('<b>x</b><i>y</i>', {RETURN_DOM_FRAGMENT:true});
console.log('RETURN_DOM_FRAGMENT  : ' + frag.constructor.name + ' childNodes=' + frag.childNodes.length);
```

真實輸出（DOMPurify 3.5.2）：

```text
SAFE_FOR_TEMPLATES 關 : <b>{{constructor.constructor('alert(1)')()}}</b>
SAFE_FOR_TEMPLATES 開 : <b> </b>
URI 預設(擋未知協定) : <a>x</a>
URI 放寬允許 custom  : <a href="custom:do-danger">x</a>
RETURN_DOM_FRAGMENT  : DocumentFragment childNodes=2
```

三塊各對應一種模式，逐塊讀：

- **`SAFE_FOR_TEMPLATES`（擋模式三）**：預設下 `{{...}}` 原封保留——因為它對瀏覽器就是純文字，DOMPurify 沒理由動它。但如果這串輸出接著餵給 Angular/Vue 之類**會把 `{{...}}` 當程式求值**的模板引擎，那串「對瀏覽器無害」的文字就在第二個引擎裡活了過來。開啟後 DOMPurify 把插值語法中和成 ` `。這正是模式三的本質：危險不在 DOMPurify 的世界觀裡，在**下一個處理者**的世界觀裡。
- **`ALLOWED_URI_REGEXP`（模式二的典型挖孔）**：預設擋掉 `custom:` 這種未知協定（輸出 `<a>x</a>`，href 被剝）；一旦你為了某個功能把 regexp 放寬到允許 `custom:`，`href="custom:do-danger"` 就原封輸出。這和 `ADD_ATTR:['onerror']` 同類——**不是 DOMPurify 漏了，是你改寬了判準**。放寬協定白名單前要問：這個協定在使用者瀏覽器裡會不會觸發導覽或執行。
- **`RETURN_DOM_FRAGMENT`（切斷二次解析）**：它不回字串，回一個 `DocumentFragment` 節點。你可以把它直接 `append` 進目標元素，**全程不經「序列化成字串再 `innerHTML`」**——模式三與 [Ch 28](./28-mutation-xss.md) 往返變異的根就被切斷了。這是「序列化後不再二次解析」在 DOMPurify API 上的現成支援，比起拿淨化字串再 `el.innerHTML = clean` 安全得多。

一句話收束：`SAFE_FOR_TEMPLATES` 是在你**無法避免**二次處理時的補償，`RETURN_DOM_FRAGMENT` 是在你**能避免**時的正解；`ALLOWED_URI_REGEXP` 則提醒你「放寬」的面向不只標籤與屬性，協定白名單同樣是你會親手挖的孔。

與放寬相反方向的旋鈕是 `FORBID_TAGS`/`FORBID_ATTR`——在預設白名單之上**再明確否決**某些標籤或屬性，當作 belt-and-suspenders：

```javascript
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
const DP = createDOMPurify(new JSDOM('').window);
const p = '<a href="/x">link</a><p>text</p><img src=y>';
console.log('預設            : ' + DP.sanitize(p));
console.log('FORBID_TAGS a   : ' + DP.sanitize(p, {FORBID_TAGS:['a']}));
console.log('FORBID_ATTR href: ' + DP.sanitize(p, {FORBID_ATTR:['href']}));
```

真實輸出（DOMPurify 3.5.2）：

```text
預設            : <a href="/x">link</a><p>text</p><img src="y">
FORBID_TAGS a   : link<p>text</p><img src="y">
FORBID_ATTR href: <a>link</a><p>text</p><img src="y">
```

`FORBID_TAGS:['a']` 把 `<a>` 這個標籤拿掉、但保留它的文字 `link`；`FORBID_ATTR:['href']` 只拿掉 `href`、保留 `<a>` 本身。用途是「我要用預設白名單，但這個系統就是絕對不准某個東西出現」——它不是放寬、是在既有防護上再加一道明確的否決，適合把「本系統的紅線」寫死在設定裡，而不依賴白名單剛好沒包含它。注意它和放寬旋鈕的心智負擔不同：放寬是「我要為此負全責」，`FORBID_*` 是「我多上一道鎖」，方向相反、風險相反。

## 對比與取捨：遇到「繞過」的正確反應

| 情境 | 錯誤反應 | 正確反應 |
|---|---|---|
| 爆出一個 DOMPurify CVE（模式一） | 「不能信 DOMPurify，改回自己寫」 | 升級到修補版；它的世界觀最接近瀏覽器，自己寫只會更糟 |
| 你的淨化漏了某向量（多半模式二） | 再加一條黑名單規則 | 檢查是不是自己 `ADD_*` 開太寬；收緊到最小允許清單 |
| 淨化輸出在模板裡又出事（模式三） | 淨化兩次 | 切斷二次解析（[Ch 28](./28-mutation-xss.md)）：`RETURN_DOM_FRAGMENT` + append；無法切斷才開 `SAFE_FOR_TEMPLATES` |
| 需要新功能要放寬 | `ADD_ATTR`/`ADD_TAGS` 全開 | 用 hooks 做逐值白名單；只開命名空間、不開事件屬性 |
| 需要允許某個自訂協定 | 放寬 `ALLOWED_URI_REGEXP` 一把全收 | 只加明確要的協定，並確認它不觸發導覽/執行；視為和屬性白名單同級的審查對象 |

核心取捨：**永遠選「最小允許 + 成熟 library + 跟進版本」，而不是「黑名單打補丁」或「自己重寫」。** 黑名單永遠追不完（[Ch 27](./27-sanitizer-vs-browser.md) 的字串層困境）；自己重寫等於把世界觀對齊瀏覽器這件最難的事再做一遍，幾乎註定做得比 DOMPurify 差。

## 踩雷集錦

1. **「連 DOMPurify 都被繞過，所以不該用」**：反了。它被繞過又被快速修補，正說明它是審查最密、世界觀最貼近瀏覽器的選擇。替代品（自己寫、黑名單）只會更糟。

2. **`ADD_TAGS`/`ADD_ATTR` 當功能開關隨手開**：每開一項都是親手挖孔。本章實測：`ADD_ATTR:['onerror']` 直接讓 `onerror` 原封輸出。放寬前先問「這會不會放行事件處理器或危險協定」。

3. **以為「開 svg/mathml profile 很危險」**：實測顯示開 profile 仍清除事件屬性——放寬命名空間 ≠ 放行 `onerror`。真正致命的是直接放行危險屬性/協定。別把「所有放寬」一概恐慌，要分清放寬的是什麼。

4. **鎖死版本不升級**：模式一的繞過靠「跟進版本」防。把 sanitizer 版本鎖死幾年，等於停在某個已知有繞過的世界觀上。SCA + 自動升級要涵蓋 sanitizer。

5. **只靠 sanitizer、沒有 CSP**：sanitizer 是第一道牆，CSP 是縱深。沒有 CSP，一旦 sanitizer 有新繞過（模式一），就沒有第二道防線。兩者是互補、不是二選一。

6. **只盯著標籤與屬性白名單、忘了協定白名單**：`ALLOWED_URI_REGEXP` 放寬同樣是挖孔。本章實測：放寬到允許 `custom:` 協定後，`href="custom:do-danger"` 原封輸出。「放寬」的面向包含標籤、屬性、**協定**三類，三類都要過差分。

7. **拿淨化字串再 `el.innerHTML = clean`，白白製造一次重解析**：既然 DOMPurify 能用 `RETURN_DOM_FRAGMENT` 直接回 DOM 節點給你 `append`，就別再把它序列化成字串、又塞回 `innerHTML`——那一步就是模式三的往返窗口，而且完全可以不要。

> 橫向對照：[`web_exploitation`](../web_exploitation/08-advanced-client-side-xss.md) 從攻擊視角示範 XSS 利用鏈與繞過 CSP 的手法。把它和本章 checklist 對照——攻擊方怎麼找 sanitizer 的孔、怎麼繞 CSP，正是你設定防護時要預先堵住的。防守要先懂攻擊怎麼挑縫，才知道縱深該疊幾層。

## 收到繞過回報時的決策流程

把「遇到繞過的正確反應」展開成可照著走的步驟——這是你或你的團隊收到一份「我們的淨化被繞過了」回報時該做的事：

1. **先用 harness 重現，確認它是真漏洞還是誤報。** 把回報的 payload 丟進 [練習 E](./practice-e-mxss-differ-harness.md) 的差分 harness，看淨化輸出重解析後是否真有活節點。很多「繞過回報」其實是誤報（輸出在某個 context 看起來危險、實際被擋）。先有可重現的客觀訊號，再往下走。

2. **判斷它屬於三種模式的哪一種。** 問三個問題：(a) 用的是**預設設定還是放寬過的設定**？若放寬過，先懷疑模式二。(b) 淨化輸出**之後有沒有被二次解析**（模板、`innerHTML`、拼接）？有的話懷疑模式三。(c) 兩者都沒有、預設設定也中——才可能是模式一（library 核心）。

3. **模式二（設定過寬）→ 收緊，不是加黑名單。** 找出是哪個 `ADD_*`／放寬的 URI 規則放行了它，用 hooks 逐值白名單取代整類放開。本章實測的 `ADD_ATTR:['onerror']` 就是這類——移除它，洞就關了。

4. **模式三（二次解析）→ 切斷往返。** 把「淨化後再 `innerHTML`」改成 `RETURN_DOM_FRAGMENT` + `append` 節點或 `textContent`；無法改就開 `SAFE_FOR_TEMPLATES` 並用不動點測試驗證（[Ch 28](./28-mutation-xss.md)）。這兩者的分工要記牢：append 節點是「讓往返不發生」的正解，`SAFE_FOR_TEMPLATES` 是「往返無法避免時」的補償，別用補償去取代正解。

5. **模式一（核心）→ 回報上游、升級、暫時用 CSP/縮小允許清單擋著。** 這是少見但真實的情況。負責任揭露給 DOMPurify 團隊（他們修得很快），同時用 CSP 與更嚴的允許清單當臨時縱深，等修補版出來再升級。

6. **無論哪種，把這個 payload 永久加進 harness。** 這是最重要的一步：讓這個繞過再也不會悄悄回來（迴歸）。一個被修過的洞若沒進迴歸集，下次改設定時很可能復活。

這個流程把「恐慌 / 亂打補丁」換成「分類 → 對症 → 迴歸」。注意前五步每一步都指向本課前面章節的具體做法，第六步則讓 [練習 E](./practice-e-mxss-differ-harness.md) 的 harness 成為團隊的長期資產。

## 進階：一份 sanitizer 安全設定 checklist

把全章收斂成可勾選的清單。對任何使用 DOMPurify（或同類 DOM 層淨化器）的系統逐項檢查：

**版本與供應鏈**
- [ ] sanitizer 版本在 SCA 監控內，有新版（尤其安全修補）能在數天內升級（擋模式一）。
- [ ] 鎖定的版本不是已知有未修繞過的版本。

**允許清單（最小化）**
- [ ] 預設設定優先；每一個 `ADD_TAGS`/`ADD_ATTR`/`ALLOWED_*` 都有明確的功能理由，並記錄在案。
- [ ] 沒有放行任何事件屬性（`on*`）、`javascript:`/`data:` 等危險協定（除非經過 hook 逐值驗證）。
- [ ] `ALLOWED_URI_REGEXP` 若有放寬，列出放行了哪些協定、各自為什麼安全（協定白名單和標籤/屬性白名單一樣要審）。
- [ ] 需要細緻控制時用 **hooks 做逐值白名單**，而非整類放開；hooks 本身納入差分測試。

**不動點 / 二次解析（擋模式三）**
- [ ] 淨化輸出**不會**再被當 HTML 解析第二次（不經 `innerHTML` 二次賦值、模板重組、字串拼接後再插入）。若無法避免，啟用 `SAFE_FOR_TEMPLATES` 並測不動點（[Ch 28](./28-mutation-xss.md)）。
- [ ] 能把淨化結果以 DOM 節點（而非字串）傳遞的路徑，優先走節點傳遞（`RETURN_DOM_FRAGMENT` + `append`，而非 `innerHTML = clean`）。
- [ ] 若輸出會進 Angular/Vue 等模板引擎，確認插值語法（`{{...}}`）已由 `SAFE_FOR_TEMPLATES` 中和或在該引擎層自動轉義。

**縱深防禦**
- [ ] 有 CSP 作為第二道牆（至少 `script-src` 不含 `unsafe-inline`、限定來源），sanitizer 失手時仍擋得住執行。
- [ ] 高風險渲染（富文字、匯入、貼上）放在 cross-origin isolated / 受限 origin（如 Joplin 的 Markdown viewer），縮小 mXSS 的可及範圍。

**偵測（放進 CI）**
- [ ] 有一份 mXSS 差分 harness（[練習 E](./practice-e-mxss-differ-harness.md)），對一組向量跑「淨化 → 瀏覽器重解析 → 檢查活節點 / 不動點」。
- [ ] 向量集涵蓋：命名空間（svg/math）、raw-text（style/xmp）、註解邊界（Joplin 類）、往返/貼上（Trix 類）。
- [ ] 每次改 sanitizer 設定、升級版本，harness 自動重跑。

這份 checklist 就是本 Part 的防禦總成——它把 [Ch 26](./26-html-tolerant-parsing.md)–[Ch 29](./29-case-joplin-xmind.md) 的機制全部轉成可勾選的配置與測試動作。

## 本章重點整理

- DOMPurify 繞過史的三種模式：**(1) 新解析邊界/瀏覽器行為改變**（team 修 + 你跟版本）、**(2) 設定過寬**（你的責任，最常見）、**(3) 輸出被二次解析**（你的架構）。
- 實測證明：DOMPurify 3.5.2 預設設定對經典 mXSS 向量（含 mglyph/mtext、svg+style）是硬的；今天的「繞過」絕大多數是 `ADD_ATTR:['onerror']` 這類自己挖的孔。
- 放寬要分清對象：放寬命名空間（svg/mathml profile）仍清事件屬性；致命的是直接放行危險屬性/協定。需要放寬時用 **hooks 逐值白名單**。
- 遇到繞過的正確反應：升級 + 最小允許 + 切斷二次解析 + CSP 縱深，而非「改回自己寫」或「加黑名單補丁」。
- 三個對應模式的設定旋鈕：`ALLOWED_URI_REGEXP`（模式二，協定白名單也是會挖的孔）、`SAFE_FOR_TEMPLATES`（模式三的補償）、`RETURN_DOM_FRAGMENT`（模式三的正解，直接回 DOM 節點切斷往返）。
- 全章收斂成一份 sanitizer 安全設定 checklist：版本、最小允許清單（含協定）、不動點/二次解析、CSP 與 Trusted Types 縱深、CI 差分 harness。

## 自我檢核

- [ ] 能把一個 DOMPurify 繞過歸類到三種模式之一，並說出防禦責任在誰。
- [ ] 能用實測解釋「為什麼今天的繞過多半是設定過寬，而非核心漏洞」。
- [ ] 能分辨「放寬命名空間」和「放行危險屬性」的風險差異。
- [ ] 能用 hooks 把「放寬一個屬性」收斂成「白名單內才留」。
- [ ] 能說出 `SAFE_FOR_TEMPLATES`、`ALLOWED_URI_REGEXP`、`RETURN_DOM_FRAGMENT` 各對應哪種模式，以及哪個是補償、哪個是正解。
- [ ] 能解釋「協定白名單」為什麼和標籤/屬性白名單一樣是會被挖的孔。
- [ ] 能說出遇到新繞過時的正確四步反應。
- [ ] 能照 checklist 審查一個真實系統的 sanitizer 設定。

## 延伸閱讀

### 工具 / 官方

- **[DOMPurify（cure53）README 與 Security Goals](https://github.com/cure53/DOMPurify)**
  - **讀哪裡**：配置選項（`ADD_TAGS`/`ADD_ATTR`/`USE_PROFILES`/`SAFE_FOR_TEMPLATES`）與 hooks API；release 頁的安全修補紀錄。
  - **和本章的關聯**：本章 checklist 的每一項都對應這裡的某個選項。

- **[DOMPurify demo / hooks 範例](https://github.com/cure53/DOMPurify/tree/main/demos)**
  - **讀哪裡**：hooks 的實際用例——如何逐節點/逐屬性做白名單。
  - **和本章的關聯**：進階節 hooks 做法的更多樣板。

### 部落格 / 研究

- **[Bypassing DOMPurify 系列 / mXSS 研究](https://research.securitum.com/)** — Michał Bentkowski 等
  - **這篇說什麼**：歷年 DOMPurify 繞過的技術拆解，正是本章「模式一（新解析邊界）」的實證來源。
  - **讀哪裡**：挑一兩篇命名空間相關的繞過細讀，對照本章 svg/math 向量。
  - **為什麼值得讀**：讓你看到模式一真實長什麼樣、以及為什麼修得快。

### 標準 / 縱深

- **[Content Security Policy Level 3（W3C）](https://www.w3.org/TR/CSP3/)**
  - **讀哪裡**：`script-src`、`unsafe-inline`、nonce/hash——sanitizer 失手時的第二道牆。
  - **和本章的關聯**：checklist 的「縱深防禦」一節。

- **[Trusted Types（W3C Draft）](https://www.w3.org/TR/trusted-types/)**
  - **讀哪裡**：`require-trusted-types-for 'script'` 如何把 `innerHTML` 等 sink 強制走一個 policy（通常就是 DOMPurify），讓「忘了淨化」在規格層變成執行期錯誤。
  - **前提**：先理解本章模式三與 [Ch 28](./28-mutation-xss.md) 的「二次解析」。
  - **學什麼**：比 CSP 更貼近 DOM sink 的縱深——它不是過濾內容，而是強制所有危險賦值都先經過你指定的淨化 policy，從源頭杜絕「漏了一處沒淨化」。

這一章把 Part 5 的防禦收成 checklist；接下來的練習 E 要你把「偵測」那幾項做成一個能跑的 harness。

→ [練習 E：mXSS 差分 harness](./practice-e-mxss-differ-harness.md)
