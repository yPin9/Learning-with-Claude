# Ch 26 — HTML 容錯解析：foster parenting 與 foreign content

> **目標**：搞懂 HTML5 的容錯解析（tolerant parsing）在底層怎麼把「不合法但常見」的輸入「修正」成一棵 DOM 樹——foster parenting、raw text element、foreign content 切換、屬性正規化、未閉合標籤補全——並理解每一個改寫點都是 sanitizer 可能漏判的縫隙。本章用 `parse5` 對幾段畸形 HTML 實測，貼真實輸出，收在「理解這些改寫點 = 理解你的淨化器可能在哪裡與瀏覽器分岔」。

> **環境**：Node.js v22.4.1 + `parse5`（本章實測於 Windows ACP 950 主機；`parse5` 的解析演算法直接實作 WHATWG HTML Standard，和瀏覽器同一套規則）。

## 為什麼需要這個？

[Ch 3](./03-parser-differential-theory.md) 講過容錯解析是 Postel's law 的黑暗面，也點過 HTML 是「極致的容錯文法」。Part 4 的 XML 世界裡，格式不良（not well-formed）的文件會被拒絕——XML parser 看到沒關好的標籤就報錯。HTML 剛好相反：**HTML5 規格強制要求「永不報錯」**，再畸形的輸入都要補成一棵確定的 DOM 樹。

這個「永不報錯」是整個 Part 5 的根。XML 的嚴格讓它的分歧多半是「接受性分歧」（一邊吃、一邊吐）；HTML 的「什麼都吃」讓它的分歧幾乎全是「結構性分歧」——同一串字，兩個 HTML parser 都不報錯，卻補出不同的樹。而你的 sanitizer 和使用者的瀏覽器就是兩個 HTML parser。

所以要理解 mutation XSS，不能從「怎麼繞過 sanitizer」開始，要從「HTML parser 到底對畸形輸入做了什麼」開始。你得先在腦中有一張「瀏覽器會怎麼改寫我的字串」的地圖，才看得出你的淨化器是在哪個改寫點上和瀏覽器分岔。這一章就是畫那張地圖。

## 先建立直覺

把 HTML parser 想成一個「過度熱心的秘書」。你丟給它一疊潦草、缺頁、順序錯亂的手稿，它絕不會退回來說「這不能用」，而是自作主張地：把放錯地方的段落搬到它覺得對的位置、把沒寫完的句子補完、把它認得的縮寫自動展開。最後交給你一份工整的文件——但「工整」的版本可能和你腦中想的不一樣。

```text
   你送的字串（潦草手稿）            parser（熱心秘書）         你拿到的 DOM 樹
   ─────────────────────            ─────────────────         ─────────────────
   <table>foo<tr>...        ──▶   「文字不該在 table 裡，      foo 被搬到 table 前面
                                    我幫你搬出去」              （foster parenting）

   <b>粗<i>斜</b>            ──▶   「標籤交錯了，              補成兩段 <i>
                                    我幫你關好、再開一個」      （未閉合補全）

   <svg><p>...              ──▶   「進了 svg 要換一套規則，    切換解析模式
                                    某些 HTML 標籤讓我跳出來」  （foreign content）
```

關鍵認知：**這些改寫不是 bug，是 HTML5 規格白紙黑字規定的演算法**，每個瀏覽器、每個合規的 parser 都照做。問題在於——sanitizer 看到的，往往是「改寫前」或「它自己那套改寫後」的樣子；瀏覽器最終渲染的，是「瀏覽器那套改寫後」的樣子。只要這兩套改寫在某個角落不一致，縫就開了。

> 如果你對「兩個 parser 為什麼會對同一串字分歧」還沒有直覺，先回看 [Ch 3](./03-parser-differential-theory.md) 的「容錯解析——Postel's law 的黑暗面」一節。本章是那一節在 HTML 上的具體化。

## 核心概念：五個改寫點

HTML5 的解析演算法（WHATWG HTML Standard 的 "tree construction" 一章）是一台龐大的狀態機，但從「它會動你的輸入」的角度看，可以歸納成五類改寫點。我們用 `parse5` 把每一類實際跑一遍。`parse5` 不是玩具——它是 jsdom、許多 linter 與 sanitizer 底層用的解析器，實作的就是 WHATWG 那套演算法。

先把實驗骨架架好：

```javascript
// ch26_parse5.mjs
import { parse, serialize } from 'parse5';

const cases = [
  ['foster parenting (table 裡放文字)', '<table>foo<tr><td>bar</td></tr></table>'],
  ['raw text (style 內容不當標籤解析)', '<style><img src=x onerror=alert(1)></style>'],
  ['foreign content (svg 切換解析規則)', '<svg><desc><p>x</p></desc></svg>'],
  ['未閉合標籤補全', '<b>粗<i>斜</b>體'],
  ['table 內 img 被 foster 搬出去', '<table><img src=x></table>'],
];

for (const [name, html] of cases) {
  const doc = parse(html);          // 字串 -> DOM 樹
  const out = serialize(doc);       // DOM 樹 -> 字串（看 parser 建了什麼）
  console.log('=== ' + name + ' ===');
  console.log('輸入: ' + html);
  console.log('序列化: ' + out);
  console.log('');
}
```

`parse` 把字串解析成樹，`serialize` 再把樹印回字串。這個「解析 → 序列化」的往返，讓我們看得見 parser 在中間對結構做了什麼——因為序列化出來的字串反映的是**樹的結構**，不是你原本的字串。在 CP950 主機上的真實輸出：

```text
=== foster parenting (table 裡放文字) ===
輸入: <table>foo<tr><td>bar</td></tr></table>
序列化: <html><head></head><body>foo<table><tbody><tr><td>bar</td></tr></tbody></table></body></html>

=== raw text (style 內容不當標籤解析) ===
輸入: <style><img src=x onerror=alert(1)></style>
序列化: <html><head><style><img src=x onerror=alert(1)></style></head><body></body></html>

=== foreign content (svg 切換解析規則) ===
輸入: <svg><desc><p>x</p></desc></svg>
序列化: <html><head></head><body><svg><desc><p>x</p></desc></svg></body></html>

=== 未閉合標籤補全 ===
輸入: <b>粗<i>斜</b>體
序列化: <html><head></head><body><b>粗<i>斜</i></b><i>體</i></body></html>

=== table 內 img 被 foster 搬出去 ===
輸入: <table><img src=x></table>
序列化: <html><head></head><body><img src="x"><table></table></body></html>
```

這五段輸出就是五個改寫點的現形。逐一拆開。

### 改寫點一：foster parenting（寄養）

`<table>foo<tr>...` 的 `foo`，序列化後跑到 `<table>` **前面**去了：`foo<table>...`。這就是 foster parenting——規格規定，`<table>` 內部（但不在 `<td>`/`<th>`/`<caption>` 裡）出現的文字或某些元素是「非法內容」，parser 不丟棄它，而是把它「寄養」到 table 的**前一個兄弟位置**。

第五個案例更直接：`<table><img src=x></table>`，那個 `<img>` 被搬到了 table 外面，變成 `<img src="x"><table></table>`。一個在你眼裡「包在 table 裡」的節點，瀏覽器實際上把它放到了 table 外面的 DOM 位置。

這為什麼危險？想像一個 sanitizer 的邏輯是「table 裡面只允許 tr/td，其他內容我就地處理」，它可能認為 `<table>` 內的某個片段無害（因為它會被困在 table 裡）。但瀏覽器 foster 一搬，那個節點就跳到 table 外、進了正常的 body 流，上下文完全變了。foster parenting 是 mXSS 經典向量的核心引擎之一（[Ch 28](./28-mutation-xss.md) 會看到它和 foreign content 合演）。

而且 foster parenting 有**例外清單**，這讓它更難預測。`<script>`、`<style>`、`<template>` 等在 "in table" 模式下**不會**被寄養出去：

```text
<table><script>1</script><tr>  ->  <table><script>1</script><tbody><tr></tr></tbody></table>
```

同樣放在 `<table>` 直接子層，`<img>` 被搬出去、`<script>` 卻留在裡面。「哪些搬、哪些不搬」是一張要死記的清單，而 sanitizer 若記的清單和瀏覽器的不完全一致，分歧就從這裡長出來。

### 改寫點二：raw text element（原始文字元素）

`<style><img src=x onerror=alert(1)></style>` 序列化後，`<img ...>` **原封不動留在 style 裡當文字**——它沒有變成一個 `<img>` 元素節點。因為 `<style>`（還有 `<script>`、`<textarea>`、`<title>`、`<xmp>` 等）是「raw text / RCDATA element」：一旦進入它們的內容，parser 就切換到「只找對應的結束標籤，中間一律當純文字」的模式。`<img src=x onerror=...>` 在 `<style>` 裡只是字串，不是標籤。

這一點是 mXSS 最肥的土壤：**同一段 `<img onerror>`，在 `<style>` 裡是惰性文字，一旦離開 `<style>` 的上下文就變成活的元素。** sanitizer 若在「它還在 style 裡」的狀態判它安全，而某個後續步驟（序列化後重新插入、複製貼上）讓它離開了 style，它就活過來了。Joplin 的 CVE-2025-24028（[Ch 29](./29-case-joplin-xmind.md)）正是 style 與註解的 raw-text 邊界在淨化器與瀏覽器之間對不齊。

### 改寫點三：foreign content（外來內容）切換

`<svg>` 和 `<math>` 是通往另外兩套解析規則的門——SVG 用 XML 式命名與大小寫敏感的規則，MathML 又一套。進了 `<svg>`，parser 切換到 "foreign content" 模式，標籤的命名空間（namespace）、自閉合語意、屬性大小寫全都跟著變。`<svg><desc><p>x</p></desc></svg>` 這裡 `<p>` 被留在 svg 裡，但換個寫法 `<p>` 就會讓 parser「跳出」foreign content（某些 HTML 專屬標籤是 foreign content 的「逃生口」）。

命名空間切換是 mXSS 最刁鑽的來源，因為**命名空間資訊在序列化成字串時會遺失**：一個 SVG 命名空間裡的 `<style>` 和一個 HTML 命名空間裡的 `<style>`，序列化出來都是 `<style>`，但重新解析時 parser 只會把它當 HTML `<style>`。這個「序列化遺失上下文」正是 [Ch 28](./28-mutation-xss.md) 不動點問題的機制核心。

### 改寫點四：未閉合標籤補全與交錯修正

`<b>粗<i>斜</b>體` 這段標籤交錯巢狀（`<b>` 和 `<i>` 沒有正確嵌套），parser 用「adoption agency algorithm（領養代理演算法）」修正成 `<b>粗<i>斜</i></b><i>體</i>`——注意它補出了**第二個 `<i>`**，把「體」字包起來。你寫了一個 `<i>`，DOM 裡卻有兩個。

這是結構性分歧的典型種子：領養代理演算法極其複雜，歷史上不同瀏覽器、不同 parser 版本的實作細節有過差異，而 sanitizer 如果用自己那套（簡化的）補全邏輯，補出來的樹就可能和瀏覽器不同。

### 改寫點五：屬性正規化與大小寫

這一點上面的五個案例沒直接凸顯，但 parser 一路都在做屬性正規化。單獨跑一組看得更清楚：

```javascript
// ch26_more.mjs（節錄）
import { parse, serialize } from 'parse5';
const ser = (h) => serialize(parse(h)).replace(/<\/?(html|head|body)>/g,'');
for (const h of ['<IMG SRC=X ALT=hello>', '<img/src/onerror=x>',
                 '<img src=a src=b>', '<svg><clipPath></clipPath></svg>']) {
  console.log(h + '  ->  ' + ser(h));
}
```

真實輸出：

```text
<IMG SRC=X ALT=hello>        ->  <img src="X" alt="hello">
<img/src/onerror=x>          ->  <img src="" onerror="x">
<img src=a src=b>            ->  <img src="a">
<svg><clipPath></clipPath></svg>  ->  <svg><clipPath></clipPath></svg>
```

四行各揭一條正規化規則：

- **大小寫**：標籤名 `IMG` 與屬性名 `SRC`/`ALT` 被轉小寫，但屬性**值** `X` 的大小寫保留。注意最後一行 `<clipPath>` 在 SVG 命名空間裡**大小寫被保留**（foreign content 大小寫敏感）——同一個 parser，HTML 命名空間轉小寫、SVG 命名空間不轉，這本身就是一個改寫點差異。
- **斜線當分隔符**：`<img/src/onerror=x>` 被切成 `src=""` 與 `onerror="x"` 兩個屬性。瀏覽器把 `/` 當屬性邊界。一個用正則找 `\son\w+=`（要求 `on` 前面是空白）的字串層淨化器，會因為 `on` 前面是 `/` 而漏掉這個 `onerror`——這正是 [Ch 27](./27-sanitizer-vs-browser.md) 要實測的「字串層 vs DOM 層」分歧。
- **重複屬性**：`src=a src=b` 只留**第一個** `a`。想靠「再塞一個同名屬性覆蓋」的直覺會落空。

這些「看起來無害」的正規化，正是字串層 sanitizer 最容易漏的地方——因為它們看的是字串，而瀏覽器看的是正規化後的屬性集合。

### 改寫點六：註解與偽註解——通往 Ch 29 的門

最後一類改寫點和 [Ch 29](./29-case-joplin-xmind.md) 的 Joplin 案例直接相關：HTML 對「註解」與「看起來像註解的東西」有一套獨特而反直覺的規則。

```javascript
for (const h of ['<!-- <img src=x onerror=y> -->', '<![CDATA[ <img src=x> ]]>']) {
  console.log(h + '  ->  ' + ser(h));
}
```

真實輸出：

```text
<!-- <img src=x onerror=y> -->   ->  <!-- <img src=x onerror=y> -->
<![CDATA[ <img src=x> ]]>        ->  <!--[CDATA[ <img src=x-->]]&gt;
```

- 正常註解 `<!-- ... -->`：裡面的 `<img onerror>` 被當**註解內容**保留，不是元素——和 raw text 一樣是惰性的。
- **CDATA 在 HTML 裡不是 CDATA**：HTML（非 XML）沒有 CDATA 概念，`<![CDATA[` 被當成「偽註解（bogus comment）」。注意輸出裡 `-->` 竟然出現在 `src=x` **之後**——parser 在 `x` 後面就認為註解結束了，剩下的 `]]>` 掉到註解外變成文字 `]]&gt;`。同一串字，XML parser 當它是 CDATA（裡面全是資料）、HTML parser 當它是一個在奇怪位置結束的偽註解——**兩套對「註解到哪裡結束」的規則不同**。

這就是 mXSS 經典戰場：淨化器（可能用 XML 式或自己一套的註解規則）認為某段內容被安全地包在註解裡，而瀏覽器用 HTML 的偽註解規則，在不同的位置「關閉」了註解，把原本以為是註解內容的 `<img onerror>` 釋放成活元素。Joplin 的 CVE-2025-24028（[Ch 29](./29-case-joplin-xmind.md)）根因就是「淨化器處理註解的方式和瀏覽器處理註解的方式不同」——你在這裡已經親眼看到那個「不同」長什麼樣。

## 底層機制：insertion mode 狀態機

這五個改寫點不是五條獨立規則，而是同一台狀態機在不同「插入模式（insertion mode）」下的行為。HTML5 的 tree construction 演算法維護一個當前插入模式，每讀一個 token 就依模式決定動作、可能切換模式：

```text
   token 流                插入模式              動作
   ────────                ────────              ────
   <table>          "in body"      ──▶  建 table 節點，切到 "in table"
   foo (文字)       "in table"     ──▶  ★ 非法！foster parent 到 table 前
   <tr>             "in table"     ──▶  隱式補 <tbody>，切到 "in table body"
   <td>             "in row"       ──▶  建 cell，切到 "in cell"
   ...
   <svg>            "in body"      ──▶  切到 foreign content，換一套命名空間規則
   </svg> 或逃生標籤                ──▶  切回 HTML 規則
```

兩個關鍵機制讓改寫變得不可預測：

1. **「當前插入模式」決定同一個 token 的命運。** `<img>` 在 "in body" 模式是建元素，在 "in table" 模式是 foster parent，在 raw text 模式是純文字。**同一個字串片段，落在不同模式下結果天差地別**——這就是為什麼 [Ch 28](./28-mutation-xss.md) 要強調「上下文（context）決定一切」。

2. **隱式節點補全。** `<tr>` 前面沒有 `<tbody>`，parser 自動補一個（上面輸出裡憑空出現的 `<tbody>` 就是）。這些你沒寫的節點，改變了樹的形狀，也改變了後續 token 的落點。

sanitizer 的世界觀和瀏覽器的差異，幾乎都可以追溯到「它用的插入模式狀態機和瀏覽器的不完全一致」——可能是它只實作了子集、可能是它在不同 context 下啟動解析、可能是它序列化後資訊遺失。理解狀態機，就理解了分歧的根。

## 進一步：同一片段，不同 context，不同的樹

前面說「插入模式決定 token 命運」，這有一個對防禦極關鍵的推論：**同一段 HTML 片段，被插入到不同的父元素裡，會被解析成完全不同的樹。** 這用 `parse5` 把片段包進不同父標籤再解析就看得到：

```javascript
// ch28_ctx2.mjs（本章先看現象，Ch28 講它對 sanitizer 的殺傷）
import { parse, serialize } from 'parse5';
const frag = 'x<style>y</style>z';
function wrapAndParse(open, close){
  const doc = parse(open + frag + close);
  return serialize(doc).replace(/<\/?(html|head|body)>/g,'');
}
console.log('內容片段               : ' + frag);
console.log('放進 <div>…</div>      : ' + wrapAndParse('<div>','</div>'));
console.log('放進 <table>…</table>  : ' + wrapAndParse('<table>','</table>'));
console.log('放進 <xmp>…</xmp>      : ' + wrapAndParse('<xmp>','</xmp>'));
console.log('放進 <title>…</title>  : ' + wrapAndParse('<title>','</title>'));
```

真實輸出：

```text
內容片段               : x<style>y</style>z
放進 <div>…</div>      : <div>x<style>y</style>z</div>
放進 <table>…</table>  : xz<table><style>y</style></table>
放進 <xmp>…</xmp>      : <xmp>x<style>y</style>z</xmp>
放進 <title>…</title>  : <title>x&lt;style&gt;y&lt;/style&gt;z</title>
```

同一段 `x<style>y</style>z`，四種完全不同的結果：

- 在 `<div>` 裡：`<style>` 是真正的元素。
- 在 `<table>` 裡：foster parenting 把文字 `x`、`z` 搬到 table 前，`<style>` 留在 table 內。
- 在 `<xmp>` 裡：`<xmp>` 是 raw text element，所以 `<style>` 整個是**純文字**，不是元素。
- 在 `<title>` 裡：`<title>` 是 RCDATA，`<style>` 被轉義成可見文字 `&lt;style&gt;`。

這對防禦的意義重大：**一個 sanitizer 若在「片段獨立解析」時判定它安全，無法保證它被組裝進某個特定父元素後仍然安全**——因為父元素決定了插入模式，插入模式決定了這段字會被切成什麼。這正是 [Ch 28](./28-mutation-xss.md) 要處理的「組裝破壞淨化」問題，也是本章最該帶走的一句話。

## 對比與取捨

| 解析取向 | 遇到畸形輸入 | 分歧型態 | 對安全的意義 |
|---|---|---|---|
| XML（嚴格） | 報錯、拒絕 | 多為接受性分歧 | 歧義會被擋在門外，但錯誤處理本身可能是攻擊面 |
| HTML5（容錯） | 永不報錯，補成確定的樹 | 幾乎全是結構性分歧 | 「確定」只在「同一套演算法」內成立；跨實作就分岔 |
| 字串層淨化（正則） | 看字串、不建樹 | 和「任何建樹的 parser」都分歧 | 最危險：它根本沒有「樹」的概念（[Ch 27](./27-sanitizer-vs-browser.md)） |
| DOM 層淨化（建樹後走訪） | 建樹、刪危險節點 | 和瀏覽器的分歧收斂很多，但序列化／重解析仍可能分岔 | 目前最穩，但不是沒有縫（[Ch 30](./30-dompurify-bypass-defense.md)） |

重點：HTML5 容錯解析讓「樹是確定的」只在**同一套演算法實作內**成立。sanitizer 用一套、瀏覽器用一套，一旦中間隔了「序列化成字串再重新解析」，兩套演算法就各跑各的。

## 踩雷集錦

1. **以為「HTML parser 會拒絕畸形輸入」**：這是把 XML 直覺套到 HTML。HTML5 規格強制「永不報錯」，再爛的輸入都會變成一棵樹。你不能靠「parser 報錯」當防線。

2. **以為「序列化出來的字串 = 我原本的字串」**：往返一次後，字串反映的是**樹的結構**。`<b>x<i>y</b>` 進去，`<b>x<i>y</i></b><i></i>` 出來。serialize 不是把輸入吐回來，是把 parser 建的樹印出來。

3. **以為「包在 table / style / svg 裡的東西就被關住了」**：foster parenting 會把節點搬出 table；離開 raw text 上下文後 `<style>` 裡的文字會活成元素；foreign content 的逃生標籤會跳回 HTML。「容器」在容錯解析下不是你以為的那種牆。

4. **忽略 context（插入模式）**：同一片段在 `<div>`、`<table>`、`<xmp>`、`<title>` 裡解析成四種不同的樹。任何「獨立驗證片段、再組裝進某處」的流程都踩在這個雷上。

5. **把屬性正規化當無害**：`/` 在標籤內可當屬性分隔符、大小寫會被轉、未加引號的值會被收斂。字串層比對（正則找 `onerror`）看不到這些，瀏覽器卻照做（[Ch 27](./27-sanitizer-vs-browser.md)）。

6. **以為註解／CDATA「到哪裡結束」是顯而易見的**：HTML 沒有 CDATA，`<![CDATA[...]]>` 是偽註解，它的結束位置和你直覺（`]]>`）不同；偽註解可能在你沒預期的地方關閉，把後面的內容釋放出來。「這段被包在註解裡所以安全」是最常見的誤判之一，Joplin CVE-2025-24028 就栽在這（[Ch 29](./29-case-joplin-xmind.md)）。

## 進階：再往深一層

HTML5 的 tree construction 演算法有十幾個 insertion mode、一個「active formatting elements」清單、adoption agency algorithm 這種專門處理交錯標籤的子演算法。想真正吃透分歧，值得挑三個最常惹事的機制細讀 WHATWG spec：

- **adoption agency algorithm**：處理 `<b><i></b></i>` 這種交錯格式化標籤。它會「重新寄養」節點、複製格式化元素，歷史上是瀏覽器間行為差異最多的地方。
- **foster parenting 的精確規則**：哪些元素在 "in table" 模式下會被寄養、寄養到哪個確切位置。
- **foreign content 的 integration points 與逃生標籤**：`<svg>` / `<math>` 裡哪些 HTML 標籤（如 `<p>`、`<b>`、`<font color>` 等的特定條件）會讓 parser 跳回 HTML 命名空間。這份「逃生口清單」就是 mXSS 命名空間向量的武器庫來源。

```javascript
// 一個快速探針：給任意片段看 parse5 怎麼建樹（列出元素與命名空間）
import { parseFragment } from 'parse5';
function tree(html){
  const frag = parseFragment(html);
  const out = [];
  (function walk(n, d){
    if (n.tagName) out.push('  '.repeat(d) + n.tagName +
      (n.namespaceURI && !n.namespaceURI.endsWith('xhtml') ? ' @'+n.namespaceURI.split('/').pop() : ''));
    (n.childNodes||[]).forEach(c => walk(c, d+1));
  })(frag, 0);
  return out.join('\n');
}
console.log(tree('<svg><foreignObject><div><style>x</style></div></foreignObject></svg>'));
```

把你自己構造的畸形片段丟進去，印出命名空間標註，你會開始「看得見」foreign content 的切換點——這是看懂 [Ch 28](./28-mutation-xss.md)、[Ch 29](./29-case-joplin-xmind.md) 向量的基本功。

## 動手練習

1. **重跑本章五個案例**，在每個案例「看輸出前」先自己預測 parser 會怎麼改寫，再對照真實輸出。預測錯的那幾個，就是你對容錯解析還沒建立直覺的地方。

2. **把 `<img src=x onerror=alert(1)>` 分別放進 `<div>`、`<table>`、`<style>`、`<textarea>`、`<svg>` 五個父元素**（用本章 `wrapAndParse` 的手法），看它在哪些 context 下是「活的元素節點」、哪些下是「純文字」。做一張對照表——這張表就是你理解 mXSS 的地基。

3. **用進階節的 `tree()` 探針**，餵 `<math><mtext><table><mglyph>`，觀察 parse5 在哪一步切換命名空間、哪一步切回。把它和你之後在 [Ch 28](./28-mutation-xss.md) 看到的經典向量對照。

## 本章重點整理

- HTML5 容錯解析強制「永不報錯」：任何畸形輸入都被補成一棵確定的 DOM 樹，這讓 HTML 的分歧幾乎全是「結構性分歧」（都不報錯、但樹不同）。
- 五個改寫點：foster parenting（搬出 table）、raw text element（style/script 內當純文字）、foreign content（svg/math 切換命名空間與規則）、未閉合／交錯標籤補全、屬性正規化。
- 底層是一台 insertion-mode 狀態機：**當前插入模式決定同一個 token 的命運**；命名空間資訊在序列化時會遺失。
- 同一片段放進不同父元素（context）會解析成完全不同的樹——「獨立驗證片段再組裝」是整個 Part 5 的核心雷點。
- 理解這些改寫點 = 理解你的 sanitizer 可能在哪個點上和瀏覽器分岔。

## 自我檢核

- [ ] 能解釋為什麼 HTML parser 不會像 XML parser 那樣「拒絕」畸形輸入。
- [ ] 能說出至少三個改寫點，並各舉一個 parse5 實測過的例子。
- [ ] 能解釋 foster parenting 為什麼讓「包在 table 裡」失去意義。
- [ ] 能解釋為什麼 `<style>` 裡的 `<img onerror>` 是惰性的、以及它什麼時候會「活過來」。
- [ ] 能說清楚「同一片段在不同 context 下解析成不同樹」對 sanitizer 設計的意義。
- [ ] 知道命名空間資訊在序列化時會遺失，以及這和不動點問題的關係。

## 延伸閱讀

### 官方文件 / Spec

- **[WHATWG HTML Standard — 13.2 Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)**
  - **讀哪裡**：13.2.6「Tree construction」的 insertion mode 列表；13.2.6.1 的 "foster parenting"；13.2.6.5「foreign content」；adoption agency algorithm 在 "in body" 的 end tag 處理裡。
  - **和本章的關聯**：`parse5` 實作的就是這份演算法；本章五個改寫點都能在這裡找到對應條文。
  - **注意**：整章極長，不必通讀；針對本章的五個改寫點各讀對應小節即可。

### 部落格 / 研究

- **[Reducing XSS by way of Automatic Context-Aware Escaping / mXSS 系列](https://research.securitum.com/the-curious-case-of-copy-paste/)** — Michał Bentkowski（Securitum）
  - **這篇說什麼**：從「複製貼上」切入，展示序列化 → 重解析如何讓 DOM 變異，是把本章「改寫點」接到實際 mXSS 的最佳橋樑。
  - **讀哪裡**：先讀它對 `innerHTML` 往返的說明，對照本章「序列化遺失上下文」。
  - **為什麼值得讀**：作者是 mXSS 這條研究線最主要的推手之一。

### 工具文件

- **[parse5 文件與 WHATWG 相容性說明](https://github.com/inikulin/parse5)**
  - **讀哪裡**：README 的 spec-compliance 段落——確認它實作 WHATWG tree construction，所以它的輸出可當「瀏覽器會怎麼建樹」的可信代理。
  - **和本章的關聯**：本章所有實測都靠它；之後的差分 harness（[練習 E](./practice-e-mxss-differ-harness.md)）也以它當「瀏覽器真相」。

理解了瀏覽器怎麼改寫字串，下一步就能看清：sanitizer 的「安全判定」是建立在它自己那套解析之上的，而那套和瀏覽器不一定一致。

→ [Ch 27 Sanitizer 的世界觀 vs 瀏覽器的世界觀](./27-sanitizer-vs-browser.md)
