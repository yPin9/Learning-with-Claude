# Ch 12 — 迷你 React（一）：元素與第一次渲染

> **目標**：說得出 JSX 編譯後是什麼、元素和元件差在哪裡，並用 60 行寫出能畫出排程板的迷你 React。

> **環境**：`lab/ch12/`、Vite 8.4.6（Oxc）、React 與 react-dom 19.3.1、Chromium 161。

## 為什麼需要這個？

[練習 A](./practice-a-vanilla-board.md) 不用框架做排程板，最累的不是第一次畫出來，是之後的每一次修改。換日期要清掉舊格子、搜尋要藏起幾列、選取要把舊的高亮拿掉再加新的。每多一種狀態，就多出好幾條「從這個樣子變成那個樣子」的路，漏寫一條就是一個 bug。

React 換了一個問法。你不寫「怎麼變」，只寫「在這個狀態下，畫面應該長怎樣」，從舊畫面到新畫面的差異由它去算。三種狀態兩兩互換有六條路，描述卻只有三份；狀態變成十種時，是九十條路對十份描述。

這個問法要成立，得先有一種東西可以拿來「描述畫面」：建立起來很便宜、能拿在手上比較、還沒畫之前不影響任何人。直接用 DOM 不行，DOM 節點一建立就帶著幾百個屬性，也沒有一份「上次的描述」可以拿來對照。

這三章就把這套東西親手做一遍。本章做「描述」和第一次畫出來，[Ch 13](./13-mini-react-reconciliation.md) 做更新，[Ch 14](./14-mini-react-hooks.md) 做狀態與可以暫停的渲染。目的不在做出能上線的框架，而是讓你以後看到 React 的怪現象時，腦中有一份看得懂的實作可以對照。

## 先建立直覺

把元素想成**樂譜**：

- **元素**（element）是譜上的音符：這裡一個 `div`，裡面一段文字。寫在紙上，沒有聲音。
- **元件**（component）是作曲的人。告訴作曲者「今天有兩筆預約」，交回來的是一段譜。
- **渲染器**（react-dom，或我們的迷你版）是樂團，照著譜演奏。DOM 才是真的聲音。

```
props ──▶ 元件（函式） ──▶ 元素（普通物件） ──▶ 渲染器 ──▶ DOM
          作曲              樂譜                  樂團        聲音
```

譜可以影印、修改、拿兩份來比對，都不會吵到人。同一份譜也能交給不同的樂團：react-dom 產生瀏覽器畫面，伺服器端版本產生 HTML 字串，React Native 產生手機的原生元件。

類比失準的地方：聲音演奏完就消失，DOM 會一直留在那裡。所以第二次拿到新譜時，不能當作舞台是空的。這是本章結尾會撞到的問題。

## 核心：JSX 是函式呼叫

> **語法速讀**：JSX 的標籤小寫開頭是 HTML 標籤，大寫開頭是元件。大括號裡放運算式。`className` 就是 HTML 的 `class`，換名字是因為 `class` 在 JavaScript 是保留字。

瀏覽器看不懂 JSX，Vite 會先用 Oxc 轉換。`ch12/elements.ts` 把這一段交給它：

```tsx
<div className="block" data-id={6}>
  供應商來訪
  {bookedFor && <small>（{bookedFor}）</small>}
  <Badge key="mine" text="我訂的" />
</div>
```

```bash
node ch12/elements.ts
```

```text
import { jsxs as _jsxs, jsx as _jsx } from "/mini/jsx-runtime";
export const view = /* @__PURE__ */ _jsxs("div", {
	className: "block",
	"data-id": 6,
	children: [
		"供應商來訪",
		bookedFor && /* @__PURE__ */ _jsxs("small", { children: [
			"（",
			bookedFor,
			"）"
		] }),
		/* @__PURE__ */ _jsx(Badge, { text: "我訂的" }, "mine")
	]
});
```

逐項看：

- **標籤變成第一個參數**。`div` 小寫，成了字串 `"div"`；`Badge` 大寫，成了變數 `Badge`，也就是那個函式本身。**元件沒有被呼叫**，只是被提到。
- **子節點是一個叫 `children` 的 prop**，沒有別的特殊待遇。所以元件能像傳資料一樣傳畫面。
- **`key` 被拉出來當第三個參數**，不在 props 裡。元件讀不到自己的 `key`，這一點下一章會用到。
- **`{bookedFor && …}` 原封不動**。JSX 沒有自己的條件語法，靠的是 JavaScript 的運算式，結果可能是一個元素，也可能是 `null` 或空字串。
- **第一行的匯入是自動加的**。預設是 `react/jsx-runtime`，這裡改成 `/mini/jsx-runtime`，我們就是從這個接縫把自己的實作塞進去。

`jsx` 和 `jsxs` 的差別只有一個：後者用在編譯時就看得出有多個子節點的情況，讓 React 開發版知道這些子節點不需要 `key`。迷你版兩者用同一個函式。

### 接上自己的執行階段

打包時給一個選項：

```ts
buildApp({ root: "ch12", react: { jsxImportSource: "/mini" } });
```

`ch12/tsconfig.json` 也寫了同樣的設定，型別檢查和 `node tools/dev.ts --root ch12` 都靠它找到 `ch12/mini/`。型別直接借用 React 的（`export type { JSX } from "react"`），編輯器照樣知道 `<div>` 有哪些屬性。型別在打包後不存在，所以成品裡沒有 React。

### 元素是普通物件

`jsx()` 的完整實作：

```ts
const ELEMENT = Symbol.for("mini.element");

export function jsx(type: Element["type"], props: Props, key?: unknown): Element {
  return { $$typeof: ELEMENT, type, key: key === undefined ? null : String(key), props };
}
```

它什麼都沒畫。印出來看：

```text
{
  '$$typeof': Symbol(mini.element),
  type: 'div',
  key: null,
  props: {
    className: 'block',
    children: [
      '供應商來訪',
      {
        '$$typeof': Symbol(mini.element),
        type: [Function: Badge],
        key: 'mine',
        props: { text: '我訂的' }
      }
    ]
  }
}
```

真的 React 也是這樣。打開 `node_modules/react/cjs/react-jsx-runtime.production.js`，全檔只有三十幾行，`jsxProd` 最後回傳的物件有五個欄位：`$$typeof`、`type`、`key`、`ref`、`props`。比我們多一個 `ref`，用途留到後面的章節。

「React 元素是一個元件的實例」是常見的誤會。上面的 `Badge` 還沒有執行過，沒有狀態，也沒有 DOM。它只是一張寫著「這裡要一個 Badge」的紙條，要不要執行、什麼時候執行，由渲染器決定。

## 底層機制：第一次渲染

渲染器拿到這張譜，從上往下走，每種東西有自己的處理：

```
mount(節點, 父 DOM)
  null、undefined、true、false ──▶ 什麼都不做
  字串、數字 ──────────────────▶ 建立文字節點
  陣列 ───────────────────────▶ 每一個都 mount
  元素，type 是函式 ────────────▶ 呼叫它，把回傳值拿去 mount
  元素，type 是 Fragment ───────▶ 直接處理 children
  元素，type 是字串 ────────────▶ 建立 DOM，處理 children，設定屬性，掛上去
  其他物件 ────────────────────▶ 丟例外
```

程式幾乎就是把這張表抄一遍（`ch12/mini/react.ts`）：

```ts
function mount(node: Child, parent: Node): void {
  if (node === null || node === undefined || typeof node === "boolean") return;
  if (typeof node === "string" || typeof node === "number") return void parent.appendChild(document.createTextNode(String(node)));
  if (Array.isArray(node)) return node.forEach((child: Child) => mount(child, parent));
  if (!isElement(node)) throw new Error(`普通物件不能放進畫面（鍵：${Object.keys(node).join("、")}）`);

  const { type, props } = node;
  if (typeof type === "function") return mount(type(props), parent);
  if (typeof type === "symbol") return mount(props.children, parent);

  const dom = document.createElement(type);
  mount(props.children, dom);
  for (const [name, value] of Object.entries(props)) setProp(dom, name, value);
  parent.appendChild(dom);
}
```

三個決定值得停一下：

**元件就是一次函式呼叫**。`type(props)` 這一行就是「渲染一個元件」的全部。所以元件函式要能重複執行、同樣的輸入給同樣的輸出，因為呼叫它的次數由渲染器決定，不由你決定。

**`false` 不畫，`0` 會畫**。第一行讓 `{條件 && <A />}` 成立。但 `0` 是數字，走第二行，畫面上會多一個 0。

**文字用 `createTextNode`，不經過 HTML 解析**。會議主旨寫成 `<img onerror=…>`，畫面上就是那幾個字。React 預設能擋住一大類注入攻擊，靠的就是這個選擇。

### 屬性、特性與事件

`setProp` 要處理 DOM 的一個歷史包袱。HTML 標籤上寫的叫 **attribute**，JavaScript 物件上的叫 **property**，兩者常常同名，意思不一定相同：

```ts
if (/^on[A-Z]/.test(name)) {
  if (typeof value === "function") dom.addEventListener(name.slice(2).toLowerCase(), value as EventListener);
} else if (name === "style") {
  Object.assign(dom.style, value);
} else if (name === "value" || name === "checked") {
  (dom as HTMLInputElement)[name as "value"] = value as string;
} else if (value !== null && value !== undefined && (value !== false || /^(aria|data)-/.test(name))) {
  // className → class、htmlFor → for；true 寫成空字串
}
```

- `value` 的 attribute 是「初始值」，使用者打字之後就不再反映畫面；property 才是目前的內容。
- `disabled={false}` 要整個拿掉，因為 HTML 只看這個 attribute 在不在，寫成 `disabled="false"` 仍然是停用。
- `aria-hidden={false}` 剛好相反，要照寫 `"false"`。

真 React 的事件做法和我們不同：它在根節點統一監聽（原始碼裡的 `listenToAllSupportedEvents(rootContainerElement)`），事件冒泡上來再找出是哪個元件。我們一個元素掛一個監聽器，比較直白，元素很多時監聽器也很多。

## 驗證：同一份 JSX，換成真的 React

自己寫的東西怎麼知道對不對？最好的對照組就在 `node_modules`。`ch12/real/mini/` 有三個小檔，內容只是轉出真的 React：

```ts
export { createRoot } from "react-dom/client";
```

打包時把這個目錄疊上去，頁面的程式一個字都不用改，底下就換成 React 19.3.1：

```bash
node ch12/compare.ts
```

```text
gzip 後的 JavaScript：迷你版 1.9 kB，真的 React 68.6 kB
通過  排程板的 HTML 完全相同：3927 個字元
搜尋框的 HTML：迷你版 <input id="query">
             真的 <input id="query" value="">
```

`#board` 裡三間會議室、七十二個格子、兩筆預約，兩邊產生的 HTML 一字不差。搜尋框差了一個 `value=""`：真的 React 會連 attribute 一起設，我們只設 property。畫面看不出來，但如果有人用 CSS 的 `[value=""]` 選它，結果就不同。

36 倍的體積差距不要解讀成「React 很肥」。接下來兩章，你會親手加上其中一部分，再看看沒加的還有多少。

## `$$typeof` 為什麼是 Symbol

元素是普通物件，這帶來一個問題：從網路收到的 JSON 也是普通物件。假設後端有漏洞，讓人把會議主旨存成這樣：

```json
{ "type": "img", "key": null, "props": { "src": "x", "onerror": "document.title = '被注入了'" } }
```

前端寫的是 `{booking.title}`，以為是字串。如果渲染器只看「有沒有 `type` 和 `props`」，就會老實地建立這張圖，並執行 `onerror`。`compare.ts` 把檢查拿掉試了一次：

```text
沒有印章檢查：網頁標題「被注入了」，沒有錯誤
迷你版　　　：網頁標題「排程板（迷你 React）」，普通物件不能放進畫面（鍵：type、key、props）
真的 React　：網頁標題「排程板（迷你 React）」，Minified React error #31
```

擋住它的是一個 JSON 表達不出來的值。Symbol 是 JavaScript 的一種原始值，`JSON.stringify` 會略過它，`JSON.parse` 也造不出它：

```text
原本的是元素：true；繞過 JSON 的是元素：false
```

元素蓋著 `$$typeof` 這個章，渲染器只認章。React 在 0.14（2015 年）加入這個設計，[當時的 PR](https://github.com/facebook/react/pull/4832) 說明就是為了和「來自使用者 JSON 的普通物件」區分。

用 `Symbol.for("…")` 而不用 `Symbol("…")`，是因為前者在整個頁面共用同一個。頁面裡如果有兩份 React，或元素來自另一個 iframe，仍然認得彼此的章。

這道檢查守的是最後一關。真正的錯在後端收了物件、前端沒有驗證回應，那是 [Ch 10](./10-runtime-validation.md) 的工作。

## 代價：每次更新都拆掉重蓋

`createRoot` 只有這樣：

```ts
render(node: Child): void {
  const next = document.createDocumentFragment();
  mount(node, next);
  container.replaceChildren(next);
}
```

每次 `render` 都從頭做一份，再把舊的整個換掉。第一次看不出問題，打字就露餡了。搜尋框每輸入一個字，程式就重新 `render` 一次。在真的瀏覽器裡逐字按下 `tokyo`：

```text
迷你版，打 tokyo：框裡剩「t」，焦點在 BODY，畫面 89 個元素裡沿用 0 個
真的 React，打 tokyo：框裡剩「tokyo」，焦點在 INPUT，畫面 60 個元素裡沿用 60 個
```

按下 `t` 之後，舊的輸入框被丟掉，換上一個長得一樣的新框，`value` 也設對了。但游標原本在舊框裡，舊框離開頁面，焦點就回到 `body`，後面四個字全打在空氣中。

焦點只是最明顯的一項。DOM 節點身上還有許多不在描述裡的東西：捲動位置、反白的文字、輸入法組字到一半的內容、播放中的影片、正在跑的 CSS 動畫。整棵重建，全部歸零。

真 React 那行的 60 個元素，是過濾掉兩間會議室之後剩下的；它們**全部是原本的那一批**，React 只移除了不要的 29 個。所以更新時真正要回答的問題是：新的描述裡的這個 `input`，和畫面上的那個 `input`，**是不是同一個**？

### 「Virtual DOM」這個詞

你一定聽過「React 用 Virtual DOM 所以很快」。這個詞指的是本章的元素樹，加上 React 內部用來記錄的節點。[舊版官方文件](https://legacy.reactjs.org/docs/faq-internals.html)說它「比較像一種模式，不是特定的技術」，用途是撐起宣告式的寫法；新的官方文件則改用「渲染」和「提交」來解釋。

「所以很快」是誤會。產生描述、比對描述都是**額外**的工作，最後該改的 DOM 一個也沒少。手寫一行 `span.textContent = "3"`，永遠比先算出兩棵樹再發現這一行要改來得快。

它真正換到的，是你可以用「整個重畫」的方式思考，又不必付整個重畫的代價。這門課之後都說「元素樹」。

## 對比與取捨

| 做法 | 你要寫什麼 | 更新時的成本 | 容易出錯的地方 |
|---|---|---|---|
| 手動改 DOM | 每一種變化各寫一段 | 最低，只動該動的 | 漏掉某條路，畫面與資料不一致 |
| 整塊 `innerHTML` | 一份模板字串 | 整塊重建 | 失焦、捲動歸零；忘記跳脫就是注入漏洞 |
| 元素樹＋整棵重建（本章） | 一份描述 | 整棵重建 | 失焦、捲動歸零 |
| 元素樹＋比對（React） | 一份描述 | 重跑元件、比對、改差異 | 要告訴它「誰和誰是同一個」 |
| 編譯時分析（Svelte、Solid 等） | 一份描述 | 只跑和變動有關的那幾行 | 要遵守編譯器或響應式系統的規則 |

最後一列沒有整棵元素樹要比對，走的是另一條路，[Ch 45](./45-choosing-a-framework.md) 會放在一起選。

## 踩雷集錦

1. **`{items.length && <List />}`**：清單是空的時候，畫面會出現一個 `0`。改成 `items.length > 0 && …`。審查 JSX 時，`&&` 左邊只要可能是數字就停下來看。
2. **元件名稱用小寫開頭**：`<badge />` 會被當成 HTML 標籤，建立一個沒有意義的 `<badge>` 元素，函式從來沒被呼叫。TypeScript 會抓到，純 JavaScript 專案不會。
3. **把元件當普通函式呼叫**：`{Badge({ text })}` 畫面看起來相同，但樹上沒有 `Badge` 這個節點，內容直接算在外層元件頭上。等到 Ch 14 有了 hooks，它的狀態會和外層混在一起。要寫 `<Badge text={text} />`。
4. **以為建立元素就會執行元件**：`const panel = <Report />;` 沒有執行 `Report`。把它放進畫面、而且渲染器走到那裡，才會執行。反過來說，`{open && buildReport()}` 是函式呼叫，條件一成立就立刻執行。
5. **修改元素或 props**：元素是一次性的描述，改了也不會更新畫面。React 開發版會用 `Object.freeze` 凍住元素和它的 props，你一改就丟例外；正式版沒有凍，只會安靜地出現怪事。

## 進階：再往深一層

### HTML 一樣，不代表畫面一樣

`compare.ts` 最後比了幾種邊界寫法。相同的有五種，不同的有三種：

```text
不同  width: 10  →  <i></i>
      真的 React  →  <i style="width: 10px;"></i>
不同  javascript: 連結  →  <a href="javascript:alert(1)">x</a>
      真的 React  →  <a href="javascript:throw new Error('React has blocked a javascript: U…
不同  <svg>  →  <svg><path d="M0 0h9"></path></svg>（命名空間 xhtml）
      真的 React  →  <svg><path d="M0 0h9"></path></svg>（命名空間 svg）
```

- **數字樣式**：React 自動補 `px`，除了一份寫死的例外清單（`opacity`、`zIndex`、`lineHeight` 等）。CSS 不接受沒有單位的寬度，所以我們的版本什麼都沒設定，也沒有報錯。
- **`javascript:` 連結**：React 19 會換成一段丟例外的程式。這是逃生口之一，[Ch 41](./41-frontend-security.md) 會整理完整清單。
- **SVG 最值得記**。兩邊的 HTML 字串一模一樣，但我們的圖示不會顯示。`document.createElement("svg")` 建立的是一個「名字剛好叫 svg 的 HTML 元素」，要用 `createElementNS` 指定命名空間，瀏覽器才會畫。只比對 HTML 字串的測試會通過，使用者看到的是一塊空白。

### 屬性展開與 `key` 的順序

`<Badge {...props} key="k" />` 和 `<Badge key="k" {...props} />` 看似相同，編譯結果卻不一樣。後者照常呼叫 `jsx()`；前者會退回舊的 `createElement`，並改從 `/mini` 本身匯入，而不是 `/mini/jsx-runtime`。

原因是 `props` 裡可能也有 `key`。`key` 寫在展開前面時，新的轉換直接採用你寫的那個；寫在後面時，為了和舊行為相容，才走舊路。我們的迷你版沒有提供 `/mini` 這個進入點，所以前一種寫法會打包失敗。自己寫 JSX 執行階段、或用非 React 的函式庫時，會遇到這個坑。

### 為什麼是大寫與小寫

編譯器一次只看一個檔案，它不知道 `badge` 是變數還是標籤，只能靠一個看字面就能決定的規則。這和 [Ch 0](./00-environment-setup.md) 說的「轉換工具不看整個專案」是同一個限制。也因此 `<ui.Badge />` 可以用：有點號就一定不是 HTML 標籤。

## 動手練習

1. **補上 `px`**。修改 `ch12/mini/react.ts` 的 `style` 分支，讓 `width: 10` 變成 `10px`，但 `opacity: 0.5` 不變。跑 `node ch12/compare.ts`，那一行應該變成「相同」。

   <details>
   <summary>參考解答</summary>

   ```ts
   const UNITLESS = new Set(["opacity", "zIndex", "flexGrow", "flexShrink", "fontWeight", "lineHeight", "gridRow", "gridColumn", "order"]);

   for (const [key, v] of Object.entries(value ?? {})) {
     const text = typeof v === "number" && v !== 0 && !UNITLESS.has(key) ? `${v}px` : v;
     Object.assign(dom.style, { [key]: text });
   }
   ```

   這份清單不完整。真正的在 `react-dom-client.development.js` 裡搜尋 `unitlessNumbers`。React 選擇把清單寫死，代價是 CSS 每多一個沒有單位的屬性，就要跟著更新。

   </details>

2. **讓 SVG 顯示出來**。提示：命名空間要從父節點往下傳，而 `<foreignObject>` 裡面又回到 HTML。

   <details>
   <summary>參考解答</summary>

   ```ts
   const SVG = "http://www.w3.org/2000/svg", HTML = "http://www.w3.org/1999/xhtml";

   function mount(node: Child, parent: Node, space = HTML): void {
     // 前半不變，每個遞迴呼叫都把 space 傳下去
     const own = type === "svg" ? SVG : space;
     const dom = document.createElementNS(own, type) as HTMLElement;
     mount(props.children, dom, type === "foreignObject" ? HTML : own);
     // 後半不變
   }
   ```

   `<path>` 自己看不出該用哪個命名空間，要知道祖先是誰。渲染器往下走時帶著「我現在在哪種環境裡」，這個手法之後還會再出現，context 就是同一件事的通用版本。

   </details>

3. **判斷後果**。使用者個人頁寫著 `<p>{user.bio}</p>`。某天後端改版，`bio` 從字串變成 `{ text, updatedAt }`。使用者會看到什麼？應該在哪一層發現？

   <details>
   <summary>參考解答</summary>

   React 丟出「Objects are not valid as a React child」。沒有錯誤邊界的話，整頁變空白，因為一個欄位的格式改變。這道檢查寧可壞掉，也不要猜，但它發現得太晚。該在資料進門時就驗證（[Ch 10](./10-runtime-validation.md)），並用錯誤邊界把損害限制在一塊（[Ch 29](./29-error-boundaries.md)）。TypeScript 幫不上忙：型別寫的還是 `string`。

   </details>

## 本章重點整理

- JSX 編譯成 `jsx(type, props, key)`，回傳一個普通物件，叫元素。建立元素不會執行元件，也不會動 DOM。
- 元件是「收 props、回傳描述」的函式；渲染一個元件，就是呼叫它一次。
- `null`、`undefined`、布林值不畫；`0` 會畫；不認得的物件要丟例外。
- `$$typeof` 用 Symbol，因為 JSON 表達不出來，偽造的元素過不了關。
- 整棵重建的結果正確，但會丟掉焦點、捲動位置這些只存在 DOM 上的東西。

## 自我檢核

- [ ] 能把一段含條件、文字與元件的 JSX 手寫成 `jsx()` 呼叫
- [ ] 能分清楚元素、元件、DOM 節點，並說出哪一個在建立時會執行你的程式
- [ ] 能解釋 `disabled={false}` 和 `aria-hidden={false}` 為什麼要有不同的處理
- [ ] 能向同事說明 `$$typeof` 擋住哪一種攻擊、擋不住哪一種
- [ ] 聽到「Virtual DOM 所以快」時，能說出它多做了什麼、換到什麼

## 延伸閱讀

- **[React Components, Elements, and Instances](https://legacy.reactjs.org/blog/2015/12/18/react-components-elements-and-instances.html)** — React 官方部落格（2015）
  - **讀哪裡**：從「Elements Describe the Tree」到「Components Encapsulate Element Trees」
  - **學到什麼**：元素、元件、實例三個詞的正式區分。文中的 class 元件可以略過
  - **前提知識**：讀完本章
- **[Why Do React Elements Have a $$typeof Property?](https://overreacted.io/why-do-react-elements-have-typeof-property/)** — Dan Abramov（2018）
  - **讀哪裡**：整篇，約五分鐘
  - **學到什麼**：注入攻擊的完整情境，以及這道防線不負責的部分
  - **前提知識**：讀完本章；知道 XSS 是什麼更好
- **[Introducing the New JSX Transform](https://legacy.reactjs.org/blog/2020/09/22/introducing-the-new-jsx-transform.html)** — React 官方部落格（2020）
  - **讀哪裡**：「What's Different in the New Transform?」
  - **學到什麼**：為什麼現在的檔案不用寫 `import React`，以及函式庫怎麼提供自己的 `/jsx-runtime`
  - **前提知識**：看過本章的 Oxc 輸出
- **[Virtual DOM is pure overhead](https://svelte.dev/blog/virtual-dom-is-pure-overhead)** — Rich Harris（2018）
  - **讀哪裡**：整篇。作者是 Svelte 的創作者，立場鮮明，論點值得認真對待
  - **學到什麼**：比對元素樹的成本在哪裡，以及不比對的框架怎麼想這件事
  - **前提知識**：讀完本章

樂譜會換、樂團也會演奏了，現在的問題是第二次演奏時怎麼只改該改的地方。關鍵在於替新舊兩份描述裡的節點配對。

→ [Ch 13 — 迷你 React（二）：調和與 key](./13-mini-react-reconciliation.md)
