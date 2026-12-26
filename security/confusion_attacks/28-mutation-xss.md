# Ch 28 — Mutation XSS：解析序列化的不動點問題

> **目標**：把 mutation XSS（mXSS）從「一種繞過技巧」還原成它的數學本質——`parse → serialize → parse` 這個往返不是不動點（not idempotent），所以 sanitizer 在某個 DOM 狀態判定的「安全」，會在之後的某次重新解析中「變異」出新結構。用 round-trip 差分找出「不是不動點」的輸入，貼真實輸出。影響（XSS）概念帶過。收在：把 round-trip 一致性做成 sanitizer 單元測試（偵測），以及「序列化後不再二次解析／用成熟 sanitizer 的安全設定」（修補）。

> **環境**：Node.js v22.4.1 + `parse5`（+ 前兩章的 DOMPurify/jsdom）。實測於 Windows ACP 950 主機。

## 為什麼需要這個？

[Ch 27](./27-sanitizer-vs-browser.md) 給了一個操作性的判準：sanitizer 的輸出要是瀏覽器重解析後的「不動點」。這一章要回答更深的問題——**為什麼不動點會失敗？為什麼單靠「淨化一次」在數學上不可能根除這類問題？**

答案是：HTML 的「解析」和「序列化」是兩套獨立的有損轉換，它們的合成（parse 後 serialize，或 serialize 後 parse）**不保證回到原點**。一個 DOM 樹序列化成字串時會遺失資訊（命名空間、上下文），那串字串被重新解析時，parser 用遺失後的字面重建樹，重建出的可能是**另一棵樹**。sanitizer 在「淨化時的那棵樹」上判安全，但使用者的瀏覽器面對的是「重新解析後的那棵樹」。兩棵樹不同——而且新樹可能含有舊樹沒有的可執行節點。這就是 mXSS。

理解這個「不動點失敗」的機制，是防禦 mXSS 的唯一正確起點。否則你只會在「又一個繞過向量」的打地鼠裡無限循環，看不到為什麼它們層出不窮。

## 先建立直覺

「不動點（fixed point）」是個簡單的數學概念：一個函式 `f`，若 `f(x) = x`，則 `x` 是 `f` 的不動點。對一個「冪等（idempotent）」的清理函式，你期望 `f(f(x)) = f(x)`——洗一次和洗兩次結果一樣。

mXSS 的根，是 HTML 的「往返」**不是冪等的**：

```text
   你希望的世界（冪等）                   真實的世界（非冪等 → mXSS）
   ──────────────────                    ──────────────────────
   字串 x                                字串 x
     │ parse                               │ parse
     ▼                                      ▼
   樹 T  ── serialize ──▶ 字串 x'          樹 T ── serialize ──▶ 字串 x'
     （x' == x，洗幾次都一樣）                │ parse（瀏覽器再解析 x'）
                                             ▼
                                           樹 T'  ≠  T   ★ 變異發生在這一步
                                           （x' 重新解析成了不同的樹）
```

關鍵認知：**sanitizer 交出的是 `x'`（序列化後的字串），但瀏覽器會對 `x'` 再 parse 一次。** 如果 `parse(x') ≠ T`（即 `x'` 不是「parse 後 serialize」的不動點），那瀏覽器看到的樹 `T'` 就和 sanitizer 審查過的 `T` 不同。sanitizer 把 `T` 洗乾淨了，但沒人保證 `T'` 也乾淨。

mXSS 的 "mutation"（變異）就是指這個 `T → T'` 的轉變：淨化後的內容，在重新解析的那一刻「變異」出了新的、未經審查的結構。

> 如果「同一片段在不同 context 解析成不同樹」對你還不夠具體，回看 [Ch 26](./26-html-tolerant-parsing.md) 的 `<div>/<table>/<xmp>/<title>` 實驗——那就是不動點失敗的最小現場。

## 核心概念：用 round-trip 差分找「不是不動點」的輸入

把「是不是不動點」做成可跑的檢查：定義 `rt(h) = serialize(parse(h))`（一次「解析再序列化」，模擬一次瀏覽器往返），然後反覆套用，看它幾次收斂——或永遠不收斂。

```javascript
// ch28.mjs
import { parseFragment, serialize } from 'parse5';

const rt = (h) => serialize(parseFragment(h));   // 一次往返

function fixedPoint(h, maxIter=5){
  let cur = h, trace = [h];
  for (let i=0; i<maxIter; i++){
    const nxt = rt(cur);
    trace.push(nxt);
    if (nxt === cur) return { converged:true, iters:i, trace };
    cur = nxt;
  }
  return { converged:false, iters:maxIter, trace };
}

for (const h of ['<b>粗<i>斜</b>體', '<table>foo<tr><td>bar', '<p><b>x',
                 '<div></div>', 'plain text']){
  const r = fixedPoint(h);
  console.log('輸入     : ' + h);
  console.log('一次重解析: ' + r.trace[1]);
  console.log('不動點?  : ' + (r.converged ? ('是，第 '+r.iters+' 次收斂') : ('否（'+r.iters+' 次仍未收斂）')));
  console.log('');
}
```

真實輸出：

```text
輸入     : <b>粗<i>斜</b>體
一次重解析: <b>粗<i>斜</i></b><i>體</i>
不動點?  : 是，第 1 次收斂

輸入     : <table>foo<tr><td>bar
一次重解析: foo<table><tbody><tr><td>bar</td></tr></tbody></table>
不動點?  : 是，第 1 次收斂

輸入     : <p><b>x
一次重解析: <p><b>x</b></p>
不動點?  : 是，第 1 次收斂

輸入     : <div></div>
一次重解析: <div></div>
不動點?  : 是，第 0 次收斂
```

讀這個輸出要抓住「第幾次收斂」：

- `<div></div>` 和 `plain text`：**第 0 次**收斂——輸入本來就是不動點，`rt(x) == x`。
- 其他三個：**第 1 次**收斂——輸入**不是**不動點（第一次往返就變了形），但變形後的結果是不動點。

這個「第 1 次收斂」正是 mXSS 的機會窗口：**輸入 `x` 不是不動點，意思是 `rt(x) ≠ x`。** 如果 sanitizer 審查的是 `x`（或某個等價於 `x` 的 DOM 狀態），而瀏覽器渲染的是 `rt(x)`，那這兩者之間的差額就是未經審查的部分。`<b>粗<i>斜</b>體` 多長出一個 `<i>`、`<table>foo...` 的 `foo` 被搬到 table 外——這些結構變化若發生在含危險屬性的節點上，就是可執行的變異。

防禦判準因此精確化為：**sanitizer 的輸出必須是不動點（第 0 次收斂）。** 本章的 `fixedPoint` 就是量這件事的尺。

## 底層機制：序列化為什麼會遺失資訊

不動點失敗的根，在於「序列化」這一步會遺失「解析」時才有的上下文。最毒的兩類遺失：

### 遺失一：命名空間（namespace）

一個在 SVG 或 MathML 命名空間裡的元素，和一個同名的 HTML 元素，序列化出來的**字串一模一樣**，但重新解析時 parser 只會把它當 HTML。

```javascript
// ch28b.mjs（節錄）
import { parseFragment, serialize } from 'parse5';
const rt = (h) => serialize(parseFragment(h));
console.log(rt('<svg><p>x</p></svg>'));
```

真實輸出：

```text
<svg></svg><p>x</p>
```

`<p>` 原本寫在 `<svg>` 裡，一次往返後**跳到了 svg 外面**。原因：`<p>` 是 foreign content 的「逃生標籤」，解析時它讓 parser 跳出 SVG 命名空間；序列化時這個「我曾經在 svg 裡」的上下文沒了。這就是為什麼「把危險內容藏進 svg/math，淨化器以為它被困在外來內容裡、無害」是 mXSS 的經典姿勢——往返一次，它就逃出來進了 HTML 流。

### 遺失二：上下文（insertion mode / context）

更普遍的遺失是：一個片段「被放在哪個父元素裡解析」這個上下文，在序列化成獨立字串後就沒了。重新插入到不同父元素，就用不同的插入模式重新解析。[Ch 26](./26-html-tolerant-parsing.md) 的實驗在這裡是致命的：

```javascript
// 同一段內容，被組裝進不同父元素
import { parse, serialize } from 'parse5';
const frag = 'x<style>y</style>z';
const wrap = (o,c) => serialize(parse(o+frag+c)).replace(/<\/?(html|head|body)>/g,'');
console.log('<div>  :', wrap('<div>','</div>'));
console.log('<table>:', wrap('<table>','</table>'));
console.log('<xmp>  :', wrap('<xmp>','</xmp>'));
```

真實輸出：

```text
<div>  : <div>x<style>y</style>z</div>
<table>: xz<table><style>y</style></table>
<xmp>  : <xmp>x<style>y</style>z</xmp>
```

同一段 `x<style>y</style>z`：在 `<div>` 裡 `<style>` 是元素、在 `<table>` 裡文字被 foster 搬走、在 `<xmp>` 裡 `<style>` 整個是純文字。**一個 sanitizer 若在「片段自己解析」時審查它，審到的是三種結果裡的哪一種？** 無論哪一種，都不保證等於它被組裝進最終父元素後的那一種。

這就是 mXSS 最實務的觸發路徑：**「淨化一次 → 得到字串 → 把字串塞進某個模板／某個 `innerHTML` 位置 → 瀏覽器在那個新 context 下重新解析」**。淨化和最終解析之間隔了一次「序列化 + 換 context 重解析」，不動點就在這裡斷掉。

### 遺失三：格式化元素的重建（adoption agency）

第三類變異來自 [Ch 26](./26-html-tolerant-parsing.md) 提過的 adoption agency algorithm——它處理交錯的格式化元素，過程中會**複製、重建**節點。這類往返最反直覺，因為它會「無中生有」地複製出標籤：

```javascript
import { parseFragment, serialize } from 'parse5';
const rt = (h) => serialize(parseFragment(h));
console.log(rt('<b><p>1</b>2'));
```

真實輸出：

```text
<b></b><p><b>1</b>2</p>
```

你寫了一個 `<b>`，往返後 DOM 裡有**兩個** `<b>`：一個空的留在原地、另一個被「重建」到 `<p>` 內部包住 `1`。adoption agency 為了修復「`<b>` 在 `<p>` 之前開、卻在 `<p>` 之內關」這個交錯，把格式化元素 `<b>` 在新的位置重新生成了一份。

這對淨化的殺傷在於：**節點會在你沒預期的位置被複製出來。** 如果一個 sanitizer 依賴「某個危險節點只出現一次、我已經處理過那一個」的假設，adoption agency 的重建會打破這個假設——它可能把一個帶屬性的格式化元素複製到一個該屬性原本不該出現的上下文。歷史上多個瀏覽器間的 mXSS 差異就源於各家 adoption agency 實作的細微不同（這也是 [Ch 30](./30-dompurify-bypass-defense.md) 模式一「新解析邊界」的常見形狀）。

> 一個觀察：用 `parse5` 做 round-trip，上面這些變異幾乎都在**第一次**往返就收斂（`rt(rt(x)) == rt(x)`）。這不是「HTML 很安全」，恰恰相反——它說明「危險全在第一次往返」：輸入 `x` 到 `rt(x)` 那一步就定生死。所以防禦判準是「輸入是不是不動點」（`rt(x)==x`），而不是「多跑幾次會不會穩定」。多跑幾次當然會穩定，但那時變異早已發生。

### 遺失四：`<template>` 的獨立內容樹

第四類來自 [Ch 26](./26-html-tolerant-parsing.md) 提過、但這裡才見其殺傷的 `<template>`——它的內容不是放在它自己底下的一般子節點，而是放進一棵**獨立的 "template content" fragment** 裡，用專屬的 "in template" 插入模式解析。這讓「同一段 foster-parenting 觸發內容」在 `<template>` 內外有不同的逃逸終點：

```javascript
// ch28_tmpl.mjs
import { parse, serialize } from 'parse5';
const strip = s => s.replace(/<\/?(html|head|body)>/g,'');
const rt = h => strip(serialize(parse(h)));
console.log(rt('<table>foo<tr><td>bar</table>'));
console.log(rt('<template><table>foo<tr><td>bar</table></template>'));
```

真實輸出：

```text
foo<table><tbody><tr><td>bar</td></tr></tbody></table>
<template>foo<table><tbody><tr><td>bar</td></tr></tbody></table></template>
```

兩行對照：直接層的 `foo` 被 foster 到 table **前、文件頂層**；包進 `<template>` 時，`foo` 一樣被 foster 出 table，但**停在 template 的內容樹裡**，沒有再往上逃到文件層。對淨化的意義：`<template>` 是另一道「獨立 re-parse 邊界」——淨化器若把 template 內容攤平成普通子節點來審查（或反過來），審的就不是瀏覽器實際建的那棵內容樹。template 內容在渲染前是惰性的（不執行），和 `<style>` raw-text 一樣，是「現在無害、離開這個容器才活過來」的又一種宿主。

## 影響：mXSS 的後果與定位（概念帶過）

當上述變異恰好在「含事件處理器或 script 語意的節點」上發生，重新解析出的樹就含有一個可執行節點，於是 sanitizer 審查過、自以為乾淨的內容，在使用者瀏覽器裡執行了 JavaScript——這是一個標準的 XSS，影響等級隨該頁面的信任邊界而定（能讀 DOM、能發同源請求等）。本課的立場一貫：**我們在意的是「怎麼量出你的淨化器有沒有這個縫、以及怎麼補」，不是把某個頁面打下來。** 所以下面所有向量都定位為**迴歸測試向量**——用來驗證你的防護，展示即附修補。真正能不能利用、後果多大，取決於你系統的信任邊界（[Ch 4](./04-attacker-mental-model.md)、[Ch 40](./40-disclosure-impact.md)），而那正是你要在自架環境裡量的東西。

一個常被拿來當**迴歸測試基準**的經典結構是命名空間 + foster + raw-text 的疊加，形如 `<form><math><mtext></form><mglyph><style>...`。它的價值不在「拿去打誰」，而在「把它丟進你的 harness，看你的 sanitizer 設定會不會在往返後讓它變異出活節點」。我們在 [Ch 30](./30-dompurify-bypass-defense.md) 會用它對 DOMPurify 的不同設定做對照，親眼看到「預設設定擋下、設定過寬才漏」。

> 橫向對照：[`web_exploitation`](../web_exploitation/08-advanced-client-side-xss.md) 從**攻擊視角**講進階 client-side XSS（含 DOM clobbering、mXSS 的利用鏈）。本課這一章刻意只講到「會不會變異出活節點」就收手，把利用留給那門課；兩者對照著讀，你會看到同一個 mutation 機制，一邊被拿來「打穿」、一邊被拿來「量你的防護有沒有縫」——這正是本課防禦取向和攻擊取向的分工。

## 進一步：為什麼「淨化到不動點」是正確的終點

把機制講透後，防禦策略只剩兩條乾淨的路，兩條都圍繞「不動點」：

1. **淨化到不動點**：反覆 `淨化 → 檢查是否不動點 → 若否再淨化`，直到輸出是不動點為止。成熟 sanitizer（DOMPurify）內建了類似機制——它會重複處理直到穩定。但要注意：這只保證「在同一 context 下」的不動點，不保證「換 context 重組裝」後的（見下）。

2. **序列化後不再二次解析**：這是更強、更該優先的保證。如果淨化輸出之後**不會**再經過一次 HTML 解析（不被 `innerHTML` 賦值、不被模板引擎當 HTML 重組、不經複製貼上管線），那 `T → T'` 的變異步驟根本不會發生。做法包括：把淨化結果當 `textContent` 而非 `innerHTML`；或淨化後直接保留 DOM 節點、不序列化回字串再塞回去。

```text
   危險（往返發生，可能變異）            安全（切斷往返）
   ──────────────────────              ────────────
   sanitize(x) ──▶ 字串 x'             sanitize(x) ──▶ DOM 節點
                     │                               │
                     ▼ el.innerHTML = x'             ▼ el.append(node)（不經字串）
                   瀏覽器重解析 x' → T'              沒有重解析，樹就是審查過的樹
                   （T' 可能 ≠ 審查過的 T）
```

第二條路對應本課反覆講的防禦原則：**不要讓資料跨越第二次解析邊界**。[Ch 39](./39-defense-strict-parsing.md) 會把它一般化成「單一真相來源、嚴格解析、減少解析次數」。

## 不動點不是絕對的：換 context 就可能重新破壞

前面的 `fixedPoint` 在「孤立（無父元素）context」下量不動點。但真實系統幾乎不會把淨化結果放在真空裡——它會被塞進某個父元素（表格列、下拉選單、富文字編輯器的某層）。這裡有一個對防禦極關鍵、也最容易被忽略的事實：**一段在孤立 context 下是不動點的淨化輸出，換到別的父元素 context 下可能不再是不動點。** 直接跑給你看：

```javascript
// ch28_ctxfp.mjs
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
import { parse, parseFragment, serialize } from 'parse5';
const DP = createDOMPurify(new JSDOM('').window);
const strip = s => s.replace(/<\/?(html|head|body)>/g,'');
const rtIso = h => serialize(parseFragment(h));              // 孤立 context 往返
const rtCtx = (h,o,c) => strip(serialize(parse(o+h+c)));     // 換 context 往返

for (const p of ['a<div>b</div>c', '<span>x</span>']){
  const clean = DP.sanitize(p);
  console.log('淨化輸出        : ' + clean);
  console.log('  孤立往返      : ' + rtIso(clean) + '   不動點? ' + (rtIso(clean)===clean));
  console.log('  塞進 <table>  : ' + rtCtx(clean,'<table>','</table>'));
  console.log('  塞進 <select> : ' + rtCtx(clean,'<select>','</select>'));
  console.log('');
}
```

真實輸出（DOMPurify 3.5.2 + parse5）：

```text
淨化輸出        : a<div>b</div>c
  孤立往返      : a<div>b</div>c   不動點? true
  塞進 <table>  : a<div>b</div>c<table></table>
  塞進 <select> : <select>abc</select>

淨化輸出        : <span>x</span>
  孤立往返      : <span>x</span>   不動點? true
  塞進 <table>  : <span>x</span><table></table>
  塞進 <select> : <select>x</select>
```

讀這個輸出：`a<div>b</div>c` 在孤立 context 下 `不動點? true`——DOMPurify 交出的就是瀏覽器會建的樹。但一旦塞進 `<select>`，`<div>` 整個消失、文字收斂成 `abc`（"in select" 插入模式不容許 `<div>`）；塞進 `<table>` 則整段被 foster 到 table 前。**同一串「已通過不動點檢查」的字串，在不同父元素下建出了不同的樹。** 這裡的例子是良性的（內容只是消失或搬位），但換成帶屬性的節點，「換 context 讓結構重排」就和前面命名空間逃逸一樣，可能把一個屬性送進它原本不該出現的位置。

結論精確化前一節的判準：**「不動點」永遠是相對某個 context 的。** 你要量的不動點，context 必須等於你系統實際會把淨化結果塞進去的那個父元素——這正是 [Ch 26](./26-html-tolerant-parsing.md)「同一片段、不同 context、不同的樹」在防禦面的直接後果，也是本章 `fixedPoint` 必須被「換 context」版本補強的原因（踩雷第 5 條）。

## 對比與取捨

| 策略 | 保證強度 | 成本 | 殘留風險 |
|---|---|---|---|
| 淨化一次就用 | 弱 | 低 | 往返變異（本章全部案例） |
| 淨化到不動點（重複至穩定） | 中 | 中（多次解析） | 換 context 重組裝仍可能破 |
| 序列化後不再二次解析（append DOM／textContent） | 強 | 低—中（改用法） | 近乎根除往返變異 |
| 成熟 sanitizer 預設設定 + 不二次解析 | 最強（實務） | 低 | 僅剩 sanitizer 自身未修的新邊界（跟版本） |

重點：**能切斷「二次解析」就切斷它**（第三列），這比「把淨化做得更完美」更可靠。淨化到不動點是退而求其次——當你無法避免二次解析時的補償。

## 踩雷集錦

1. **以為「洗一次就乾淨」**：清理函式若不是冪等的，洗一次不代表結果穩定。HTML 往返非冪等是 mXSS 的根；你要驗的是「輸出是不動點」，不是「我洗過了」。

2. **以為「藏進 svg/math 裡的東西被困住了」**：命名空間在序列化時遺失，foreign content 的逃生標籤會讓內容在往返後跳回 HTML 流。`<svg><p>` 一次往返就變 `<svg></svg><p>`。

3. **忽略「淨化後又塞進 innerHTML」這一步**：這一步就是致命的二次解析。很多系統「淨化得很用心」，卻在模板組裝時把淨化結果當 HTML 重新塞回去，前功盡棄。

4. **以為「同一段字在哪裡解析都一樣」**：`x<style>y</style>z` 在 `<div>/<table>/<xmp>` 裡是三棵不同的樹。淨化時的 context 必須等於最終渲染的 context，否則審查的不是同一棵樹。

5. **用 round-trip 檢查時忘了「換 context」**：`fixedPoint` 預設在同一（無父元素）context 下往返。真實風險常在「換到 table/svg context」才現形——測試向量要覆蓋你系統實際會把淨化結果塞進去的那些父元素。

## 進階：把不動點檢查做成單元測試（偵測）

防禦的落地形式，是把本章的 `fixedPoint` 變成 CI 裡的 sanitizer 迴歸測試。最小骨架：

```javascript
// sanitizer 迴歸測試：淨化輸出必須是不動點，且不含可執行節點
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
import { parseFragment, serialize } from 'parse5';
const DP = createDOMPurify(new JSDOM('').window);
const rt = (h) => serialize(parseFragment(h));

function hasExecutable(html){               // 粗略但實用的「可執行節點」偵測
  const found = [];
  (function walk(n){
    if (n.tagName === 'script') found.push('script');
    (n.attrs||[]).forEach(a => { if (/^on/i.test(a.name)) found.push(a.name); });
    (n.childNodes||[]).forEach(walk);
  })(parseFragment(html));
  return found;
}

function assertSafe(payload, cfg={}){
  const clean = DP.sanitize(payload, cfg);
  const errs = [];
  if (clean !== rt(clean)) errs.push('非不動點：重解析後 = ' + rt(clean));
  const exec = hasExecutable(clean);
  if (exec.length) errs.push('冒出可執行節點：' + exec.join(','));
  return { payload, clean, pass: errs.length === 0, errs };
}
```

這個 `assertSafe` 對每個向量回報兩件事：淨化輸出是不是不動點、裡面有沒有 script/`on*`。[練習 E](./practice-e-mxss-differ-harness.md) 會把它擴充成完整 harness——加上「換 context 重解析」「語意是否和淨化前不符」「哪個設定漏了哪些向量」的自動標記，並附一張「向量 + 預期是否該被擋」的測試用例表。這就是你把本章理論變成「放進 CI、每次改 sanitizer 設定都跑一遍」的偵測資產的方式。

## 本章重點整理

- mXSS 的本質是不動點失敗：HTML 的 `parse → serialize → parse` 往返不是冪等的，所以 sanitizer 審查的樹 `T` 和瀏覽器重解析出的樹 `T'` 可能不同，差額就是未審查的攻擊面。
- 序列化會遺失兩類資訊：命名空間（svg/math 元素序列化後和 HTML 同名元素無法區分）與上下文（片段離開父元素後，重組裝到別處會換插入模式重解析）。
- 防禦判準：**sanitizer 的輸出必須是不動點（`rt(x) == x`，第 0 次收斂）**。`fixedPoint` 就是量它的尺。
- 最強的修補是**切斷二次解析**：淨化結果用 `textContent` 或直接 append DOM 節點，不經「序列化成字串再 `innerHTML`」。其次才是「淨化到不動點」。
- 偵測落地：把「淨化輸出是否不動點 + 是否冒出可執行節點」做成 CI 迴歸測試（`assertSafe`），每改設定就跑。
- 影響（XSS）隨信任邊界而定；本課把向量定位為迴歸測試基準，展示即附修補。

## 自我檢核

- [ ] 能用「不動點 / 冪等」解釋 mXSS，而不只是說「它繞過了過濾」。
- [ ] 能說出序列化遺失的兩類資訊，並各舉一個 parse5 實測過的例子。
- [ ] 能解釋為什麼「第 1 次才收斂」的輸入是 mXSS 候選、「第 0 次收斂」才安全。
- [ ] 能說清楚「淨化後塞 innerHTML」為什麼是致命的二次解析。
- [ ] 能解釋為什麼「切斷二次解析」比「把淨化做得更完美」更可靠。
- [ ] 能寫出 round-trip 不動點檢查，並知道要補上「換 context」才覆蓋真實風險。

## 延伸閱讀

### 部落格 / 研究

- **[The curious case of copy & paste（mXSS via clipboard）](https://research.securitum.com/the-curious-case-of-copy-paste/)** — Michał Bentkowski（Securitum）
  - **這篇說什麼**：複製貼上管線如何觸發「序列化 → 重解析」的變異，是不動點失敗最貼近真實的演示。
  - **讀哪裡**：整篇；特別注意它怎麼讓內容在往返後「長出」新標籤。
  - **為什麼值得讀**：mXSS 這條線的代表作者，把本章的抽象機制一一落到可見的往返上。

- **[Mutation XSS 的歷史與 DOMPurify 的對策](https://cure53.de/fp170.pdf)** — Heiderich 等（mXSS 原始論文 "mXSS Attacks"）
  - **核心貢獻**：首次系統性定義 mutation-based XSS，把「innerHTML 往返會變異」提升成一類攻擊。
  - **讀哪裡**：前半的分類與機制；後半的防禦建議對照本章修補節。
  - **和本章的關聯**：本章「不動點失敗」是這篇機制的數學化說法。

### 官方文件 / Spec

- **[WHATWG HTML — Fragment serialization / parsing](https://html.spec.whatwg.org/multipage/parsing.html#html-fragment-serialisation-algorithm)**
  - **讀哪裡**：fragment serialization 與 fragment parsing 兩個演算法對照——看出「序列化」和「解析」是兩套獨立規則，合成不保證回到原點。
  - **和本章的關聯**：不動點失敗的 spec 層根據。

- **[WHATWG HTML — The `template` element / template contents](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element)**
  - **讀哪裡**：template content 是獨立 `DocumentFragment` 的定義，以及 "in template" 插入模式。
  - **前提**：先讀過本章「遺失四」。
  - **和本章的關聯**：解釋為什麼 `<template>` 是另一道獨立 re-parse 邊界，foster 的終點和文件頂層不同。

- **[DOMPurify — "Hooks" 與重複淨化至穩定的設計](https://github.com/cure53/DOMPurify#hooks)**
  - **讀哪裡**：它如何重複處理直到輸出穩定（內建的「淨化到不動點」）。
  - **前提**：理解本章「淨化到不動點」與「切斷二次解析」兩條路的差別。
  - **學什麼**：成熟 sanitizer 怎麼把本章的不動點概念工程化，以及它為何仍不保證「換 context」後的不動點。

下一章把這套機制套到兩個真實的公開案例，看它們的根因、修補版本、怎麼偵測、怎麼修。

→ [Ch 29 案例：Joplin 與 Trix 編輯器的 mXSS](./29-case-joplin-xmind.md)
