# Ch 19 — CSS 策略：層疊、範圍與產生方式

> **目標**：看到兩條互相衝突的樣式，能說出瀏覽器依哪一步選出贏家；能分辨「撞名」和「順序」兩種病，替團隊選一種寫法，並說出它治不了什麼。

> **環境**：`lab/ch19/`、Vite 8.4.6（內建 CSS Modules 與 Lightning CSS）、React 19.3.1、Chromium 161。Tailwind、styled-components 等套件沒有安裝，相關說明依官方文件（2026-12-29 查證），未實測。

## 為什麼需要這個？

阿哲整理排程板的程式，讓編輯器自動排序每個檔案開頭的 `import`。這種修改不碰任何邏輯，審查的人看一眼就通過了。上線之後，「取消」按鈕從紅色變成黑色。

把它縮小到最少：`Button.tsx` 匯入 `button.css`，裡面是預設外觀；`MyList.tsx` 匯入 `Button.tsx` 和自己的 `my-list.css`，想把其中一顆改成紅色。

```css
/* button.css */   .button { color: black; border: 1px solid; }
/* my-list.css */  .cancel { color: red; }
```

按鈕的標籤是 `class="button cancel"`。現在只對調 `MyList.tsx` 的兩行 `import`，其他一字不動：

```bash
node ch19/order.ts
```

```text
全域 class
  取消按鈕：原本紅，對調匯入後黑
  說明與通知的顏色：先開說明 紅紅，先開通知 灰灰
```

第三行是另一個問題。「說明」和「通知」是兩個延後載入的面板，各自的 CSS 都有一條 `.note`，一個灰、一個紅。先打開哪一個，決定了**兩個面板一起**變成什麼顏色。使用者回報「有時候說明是紅的」，你在自己的電腦上照固定順序打開，永遠重現不了。

JavaScript 的模組有自己的範圍，名字不會漏出去（[Ch 5](./05-modules.md)）。CSS 沒有：每條規則都對整個頁面生效，彼此的勝負還和載入順序有關。1996 年的 CSS 是替文件設計的，一份樣式表管一頁。幾十個人寫的幾百個元件放在同一頁，是後來的事。

這一章先弄懂勝負怎麼決定，再比較各種寫法各自解決了哪一塊。顏色該怎麼命名、設計系統怎麼治理，在 [ux_leadership Ch 28](../../product/ux_leadership/28-design-tokens-components.md)，這裡不重複。

## 先建立直覺

兩條法規互相矛盾時，法律人有三個老原則，依序套用：

1. **上位優於下位**：憲法大於法律，法律大於命令。命令寫得再詳細也沒用。
2. **特別優於普通**：同一位階，講得比較具體的贏。
3. **後法優於前法**：位階相同、一樣具體，後來公布的贏。

CSS 的層疊（cascade，名字裡的那個 C）幾乎一樣：

```
        兩條規則都想決定同一個元素的 color
                      │
  位階   來源、!important、layer、style 屬性  ── 分出高下就停
                      │ 平手
  具體   特異性（id ＞ class ＞ 標籤）        ── 分出高下就停
                      │ 平手
  遠近   @scope：離範圍的根比較近的           ── 分出高下就停
                      │ 平手
  先後   在樣式表裡比較後面的
```

阿哲踩到的是最後一關。`.button` 和 `.cancel` 位階相同、一樣具體，只能比先後，而先後由 `import` 的順序決定。多數「改了樣式沒反應」的時刻，是你在第四關努力，對手在第一關就贏了。

類比失準的地方：法規沒有標示位階時，沒有人會當它是憲法。CSS 剛好相反，**沒有放進任何 layer 的規則，贏過所有放進 layer 的**。

## 核心：十一題，猜誰贏

`cascade.ts` 讓兩條規則搶同一個元素的顏色，直接問瀏覽器。先遮住第三欄自己猜：

```bash
node ch19/cascade.ts
```

| 兩條規則（`t` 是那個元素） | 贏的 | 決定勝負的是 |
|---|---|---|
| `.a { red } .b { blue }`，元素寫 `class="b a"` | 藍 | 樣式表裡的順序。`class` 屬性裡誰先誰後沒有意義 |
| `.t.t { red } .t { blue }` | 紅 | 特異性。同一個 class 寫兩次也算兩個 |
| `#p { red }` 在父層，`* { blue }` | 藍 | 繼承來的值不參加比賽，任何直接選到它的規則都贏 |
| `:where(#t) { red } p { blue }` | 藍 | 特異性。`:where()` 裡面不管寫什麼都算 0 |
| `#none, .card { .t { red } }` 對 `.card .t.t { blue }` | 紅 | 特異性。巢狀的外層取清單裡最高的，見下方 |
| `@layer base { #t { red } } p { blue }` | 藍 | layer。有 layer 的 id 輸給沒有 layer 的標籤 |
| 名單寫 `@layer base, page;`，內容倒著寫 | 藍（page） | layer 的先後看名單，不看內容出現在哪 |
| `@layer base { p { red !important } } #t { blue !important }` | 紅 | 加上 `!important` 後，layer 的順序整個反過來 |
| `#t { red }` 對 `style="color: blue"` | 藍 | `style` 屬性比任何選擇器都高 |
| `@scope (.dark)` 與 `@scope (.light)`，淺包深 | 紅（dark） | 離範圍的根比較近 |
| 同一題寫成 `.dark .t` 與 `.light .t` | 藍（light） | 樣式表裡的順序，和巢狀關係無關 |

> **語法速讀**：`@layer 名字 { … }` 把規則放進一個有名字的位階。`@scope (.dark) { … }` 限制規則只對 `.dark` 裡面生效。規則裡面可以再寫規則，叫巢狀（nesting），`&` 代表外層選到的元素。

第五題值得多看一眼，因為巢狀寫法讀起來很無害。外層是 `#none, .card`，頁面上根本沒有 `#none`，元素是透過 `.card` 選到的。但瀏覽器把外層當成 `:is(#none, .card)`，特異性取其中最高的，於是這條規則帶著一個 id 的分數。把不相干的選擇器用逗號併在一起再往裡面寫，會默默墊高分數。

第八題的反轉是刻意的。最低的 layer 通常放重設與基本規則，它若寫了 `!important`，意思是「這條誰都不能動」，例如 `[hidden] { display: none !important }`。順序不反轉的話，越底層的堅持反而越容易被推翻。

最後兩題是同一個畫面的兩種寫法：淺色頁面裡放一塊深色區域。後代選擇器只問「祖先裡有沒有」，兩條都符合，結果靠順序碰運氣；`@scope` 會比遠近。它在 2026-03 才進入所有主要瀏覽器，舊版瀏覽器會整段忽略，要用先看你的使用者。

## 兩種病，要兩種藥

回到開頭的兩個現象。它們常被一起稱為「CSS 全域污染」，其實原因不同：

- **撞名**：兩個人取了同一個 class 名稱。
- **順序**：兩條規則刻意疊在同一個元素上，誰贏由載入順序決定。

`order.ts` 用三種寫法各跑一次：

```text
CSS Modules
  取消按鈕：原本紅，對調匯入後黑
  說明與通知的顏色：先開說明 灰紅，先開通知 灰紅
@layer
  取消按鈕：原本紅，對調匯入後紅
  說明與通知的顏色：先開說明 紅紅，先開通知 灰灰
兩者一起用
  取消按鈕：原本紅，對調匯入後紅
  說明與通知的顏色：先開說明 灰紅，先開通知 灰紅
```

| | 撞名 | 順序 |
|---|---|---|
| CSS Modules | 治好 | **沒治** |
| `@layer` | **沒治** | 治好 |
| 兩者一起 | 治好 | 治好 |

很多團隊導入 CSS Modules 之後，以為樣式問題結束了，接著在某次整理 `import` 時又遇到顏色翻轉。

### CSS Modules 做了什麼

檔名以 `.module.css` 結尾，Vite 就把它當成模組。你寫的 `.note` 會被換成不會重複的名字，並匯出一份對照表：

```tsx
import css from "./help.module.css";

export default function Help() { return <p className={css.note} id="help">說明</p>; }
```

打包後的三個 CSS 檔：

```text
CSS Modules 打包後的內容：
  ._button_1g5p4_1{color:#000;border:1px solid}._cancel_7jsob_1{color:red}
  ._note_1rp9r_1{color:gray}
  ._note_1uyiy_1{color:red}
```

兩個 `.note` 變成不同的名字，撞名消失。瀏覽器拿到的仍是普通的全域 CSS，只是名字不可能相同，所以叫它「範圍」不太精確，它做的是改名。

看第一行：`_button_` 在前、`_cancel_` 在後，這個順序仍然來自 `import`。改名碰不到它。

### `@layer` 做了什麼

在程式最前面匯入一份只有名單的檔案：

```css
/* layers.css，main.tsx 的第一個 import */
@layer components, pages;
```

之後 `.button` 寫在 `@layer components { … }` 裡，`.cancel` 寫在 `@layer pages { … }` 裡。勝負在第一關就決定，永遠走不到第四關。

名單一定要**先**出現。沒有名單時，layer 的高低依第一次出現的順序決定，又回到看 `import` 的臉色。

## 套用到排程板

`ch19/app/src/style.css` 把 v1 的樣式放進兩個 layer，並加上三件 v1 做不到的事。淺色主題的配色不變：

```css
@layer base, board;

@layer base {
  :root {
    color-scheme: light;
    --surface: light-dark(#fff, #1d232c);
    --muted: light-dark(#5b6675, #a9b4c2); /* 次要的字 */
    --other: light-dark(#5b6675, #4a5564); /* 別人的預約，上面放白字 */
    /* … */
  }
  :root[data-theme="dark"] { color-scheme: dark; }
}
```

元件自己的 CSS（例如 Ch 21 的 `form.css`）不放進 layer，所以永遠贏過這份共用樣式，不必管 `main.tsx` 裡誰先匯入，也不必為了蓋過它而把選擇器越寫越長。這就是「沒有 layer 的最大」的用處：共用的往下放，個別的留在外面。導入第三方樣式也一樣，`@import "vendor.css" layer(vendor)` 一行就能讓整包降到你底下。

三件新的事，逐一驗收：

```bash
node ch19/board.ts
```

### 容器查詢：問自己的寬度

```css
#board { container: board / inline-size; }
@container board (width < 740px) {
  .row { --name: 68px; --cell: 22px; }
}
```

```text
v1：CSS gzip 0.8 kB，一打開用到 95%；視窗 1000 px 時板子要橫向捲動 79 px
ch19/app：CSS gzip 1.1 kB，一打開用到 94%；視窗 1000 px 時板子要橫向捲動 0 px
```

v1 用 `@media` 問視窗多寬。視窗 1000 px 時它認為很寬，維持兩欄，但側欄佔走 280 px，板子實際分到的不夠，於是出現橫向捲軸。媒體查詢回答的是「視窗多寬」，元件想知道的是「**我**分到多寬」。容器查詢直接問後者，同一個元件放進側欄或主欄都會自己調整。

### `:has()`：不必多傳一個 prop

選到某一格時，讓那一列的名稱變粗：

```css
.row:has(.slot.on) .room { font-weight: 700; }
```

```text
選 Seoul 16:00 之後，名稱的粗細：Taipei 400、Tokyo 400、Seoul 700
```

這種「裡面有某個狀態，外面跟著變」的外觀，以前得把 state 往上提或多傳一個 prop。`:has()` 讓 CSS 自己看，React 一行都不用改。界線也很清楚：只影響**外觀**才這樣做。如果同一個判斷也要改文字或行為，就放在 React 裡，別讓兩邊各判斷一次。

### `light-dark()`：深色模式，以及它抓到的問題

`light-dark(甲, 乙)` 依目前的 `color-scheme` 二選一。設計 token 只寫一次，主題切換就是換 `color-scheme`。

實作時先遇到一個 v1 埋下的問題。`--other` 這個變數同時當「次要文字的顏色」和「別人預約的底色」，淺色主題下剛好都是 `#5b6675`。到了深色主題，文字要變亮、底色要維持暗，一個變數無法同時做到，只好拆成 `--muted` 和 `--other`。這就是 token 要照用途命名的原因。

接著疊上 Ch 21 的表單，送出一張空白主旨，用 axe 檢查對比：

```text
對比不足：淺色 0 處，深色 1 處
  #title-error 2.72:1
背景：原本 rgb(246, 247, 249)；用 JavaScript 設 color-scheme rgb(246, 247, 249)；用 data-theme rgb(20, 24, 31)
```

`form.css` 裡的紅色寫死成 `#b3261e`，在深色背景上只有 2.72:1，低於 4.5:1 的門檻。寫死的顏色在只有一種主題時完全正常，所以深色模式的工作量不在新增一組色票，在找出全部寫死的地方。排程板因此先不開放深色，預設維持淺色。

最後一行是打包工具帶來的意外。用 JavaScript 設定 `document.documentElement.style.colorScheme = "dark"`，照規格應該換色，實際上背景沒動。Vite 預設支援到 Chrome 111，那時還沒有 `light-dark()`，於是 Lightning CSS 把它改寫成自訂屬性，並在每個寫了 `color-scheme` 的 CSS 規則旁邊補上切換用的變數。從 JavaScript 設定時，沒有人去切換那些變數。

所以：**你寫的 CSS 不是送出去的 CSS**。除錯時看瀏覽器收到的那份；切換主題用 `data-theme` 這種寫在 CSS 裡的條件。

## 底層機制：在執行期產生 CSS 要付什麼

還有一派做法把樣式寫在 JavaScript 裡，元件渲染時才產生 class 並插入規則，叫執行期 CSS-in-JS。它很吸引人：沒有撞名，樣式可以用 props 計算，刪掉元件樣式就跟著消失。

`ch19/src/css.ts` 用四十行做出一個。核心是這幾行：

```ts
export function cssNow(style: Style): string {
  const body = serialize(style), name = hash(body);   // 內容相同，名字就相同
  insert(name, body);                                 // 第一次看到才插入規則
  return name;
}

export function useCss(style: Style): string {
  const body = serialize(style), name = hash(body);
  useInsertionEffect(() => insert(name, body));       // 渲染時只算名字，提交時才插入
  return name;
}
```

差別在插入的時機。用 Transition 打開 200 列，React 會分段渲染、中途讓出（[Ch 14](./14-mini-react-hooks.md)）：

```bash
node ch19/runtime.ts
```

```text
渲染時插入
  打開 200 列：樣式重算超過 5 次
  拖動滑桿 60 步：樣式表多出 60 條規則
useInsertionEffect
  打開 200 列：樣式重算 1 次
  拖動滑桿 60 步：樣式表多出 60 條規則
React 的 <style precedence>
  打開 200 列：樣式重算 1 次
  拖動滑桿 60 步：樣式表多出 60 條規則
靜態 CSS＋style
  打開 200 列：樣式重算 1 次
  拖動滑桿 60 步：樣式表多出 0 條規則
```

（實際跑出來是十幾次，隨機器快慢變動，所以腳本印「超過 5 次」。）

渲染途中插入，每讓出一次，瀏覽器就得為新規則重算一次。改用 `useInsertionEffect` 集中到提交時，剩一次。React 特地為函式庫作者加了這個 hook，一般應用程式用不到。

第二個數字沒有被它救回來：把會連續變化的值寫進樣式，每個值都是一條新規則，而且留在表裡不會消失。

插入一條規則到底多貴？量一次「只有一個元素要變色」：

```text
頁面有 200 個元素：插入規則約 0.2 ms，改 style 屬性約 0.05 ms
頁面有 4000 個元素：插入規則約 1 ms，改 style 屬性約 0.05 ms
頁面有 40000 個元素：插入規則約 9 ms，改 style 屬性約 0.05 ms
```

最後真正變色的都只有一個元素，插入規則的成本卻隨頁面變大：瀏覽器收到新規則，得先找出頁面上有誰符合。改 `style` 屬性指名道姓，不用找。（這是 Chromium 161 的行為，其他瀏覽器未測；數字每次不同，看成長的方式。）

React 文件把兩件事講得很直接：不建議在執行期插入 `<style>`；`useInsertionEffect` 解決「時機不對」，解決不了「重算變多」。它建議的組合就是上面第四種：**靜態的樣式用 CSS 檔，會變的值用 `style` 屬性**。

### 和伺服器渲染的衝突

效能之外，更棘手的是架構。渲染時才知道有哪些樣式，在伺服器上就會遇到兩個問題：

- **串流**：HTML 分批送出（[Ch 31](./31-ssr-hydration-streaming.md)），每一批用到的樣式要趕在那一批 HTML 之前送到，否則使用者先看到沒有樣式的內容。函式庫必須和框架配合，逐批收集。
- **Server Components**：它們沒有 state、effect，也讀不到 context（[Ch 32](./32-server-components.md)）。許多函式庫用 context 傳主題、記錄插入過什麼，這條路整個斷掉。

styled-components 的維護者 2025-03 [宣布專案進入維護模式](https://opencollective.com/styled-components/updates/thank-you)，列出的理由就包括 Context 在 Server Components 不能用，以及生態系已經離開 CSS-in-JS。但「它死了」也不對：6.3 版起支援 Server Components，2026-12 仍有新版本發布，7 版在預覽。[Next.js 文件](https://nextjs.org/docs/app/guides/css-in-js)（2026-12-15 更新）列出十多個支援的函式庫，Emotion 還在「進行中」。

對既有專案的結論是：不必因此急著重寫，新專案則少有理由選它。

## 會變的值放哪裡

`style` 屬性常被說成壞習慣。排程板的預約區塊就用了它：

```tsx
<div className="block" style={{ gridColumn: `${from} / ${to}` }}>
```

起訖時間有幾百種組合，不可能替每種寫一個 class。這正是它的用途：**值來自資料**。反過來，`style={{ color: "red", padding: 8 }}` 這種寫死的就該搬進 CSS，因為 `style` 屬性寫不了 `:hover`、媒體查詢，又高過所有選擇器，別人很難覆寫。

兩者可以接起來：用 `style` 傳一個自訂屬性，怎麼用由 CSS 決定。

```tsx
<div className="bar" style={{ "--used": 0.4 }} />      // .bar { width: calc(var(--used) * 100%) }
```

TypeScript 會擋下這一行（TS2353），因為型別定義裡沒有 `--` 開頭的屬性。與其每處寫 `as`，在一個地方補上型別：

```ts
declare module "react" {
  interface CSSProperties { [name: `--${string}`]: string | number | undefined }
}
```

這樣 `colr` 之類的拼錯仍然會被抓到（TS2561）。

## 對比與取捨

| 寫法 | 撞名 | 順序 | 會變的值 | 主要代價 |
|---|---|---|---|---|
| 全域 CSS＋命名規則 | 靠紀律 | 沒管 | `style`／變數 | 人多就守不住；沒人敢刪舊的 |
| CSS Modules | 有 | 沒管 | `style`／變數 | 名稱和元件分在兩個檔案 |
| utility class（Tailwind） | 沒有自訂名稱可撞 | 同一元素不要放兩個衝突的 | `style`／變數 | 標籤很長；要學一套詞彙 |
| 建置時產生（vanilla-extract、StyleX） | 有 | 看工具，StyleX 有自己的合併規則 | 編譯成變數 | 綁定建置外掛；樣式要能在建置時算出來 |
| 執行期 CSS-in-JS | 有 | 函式庫決定 | 直接用 props | 本章量到的成本；和伺服器渲染的整合 |

除了前兩列，其他三種未實測。

Tailwind 的文件坦白寫著：同一個元素放兩個衝突的 class，贏的是**樣式表裡**比較後面的，和你寫的順序無關，所以根本不該同時放。這就是十一題裡的第一題。包了一層元件、又允許外面傳 `className` 進來覆寫時，utility 寫法一樣會遇到順序問題。

「CSS 用不到的部分」也該量。排程板 v1 一打開就用到 95%，沒有清理的必要。多頁共用一份全站樣式的老專案，這個數字常常低很多，這時才值得依路由切開（延後載入的元件，Vite 會自動把它的 CSS 切成獨立的檔）。utility 寫法的賣點之一就在這裡：class 會重複使用，CSS 不會跟著功能一直長。

本課的選擇：共用樣式放進 layer，元件的 CSS 留在 layer 外並用自己的前綴。排程板只有十個左右的元件，還沒有撞名的問題。元件超過一個人記得住的數量，就改用 CSS Modules 加 `@layer`。

## PO 與 CTO 怎麼用這一章

**PO**：「加個深色模式」聽起來是換一組顏色。估算之前先問工程師兩個數字：有多少處顏色是寫死的，以及有沒有一個變數兼兩種用途。答案決定這是兩天還是兩個月。也可以先出「跟著系統」這一種，不做切換按鈕。

**CTO**：評審樣式方案時，用本章的兩種病當檢查表：「兩個人取同名會怎樣？」「自動排序 `import` 會怎樣？」提案的人答得出第一題、答不出第二題很常見。

有人提議從 CSS-in-JS 遷移走，先分清楚動機。要採用 Server Components，那是真的限制，確認函式庫的支援現況再決定。理由若是「大家都不用了」，就要一份自己產品的量測：樣式重算佔了多少時間？寫死與動態的樣式各幾處？遷移可以逐元件進行，沒有理由停下功能開發來做。

## 踩雷集錦

1. **用 `!important` 解決衝突**：它把這條規則搬到另一個賽場，下一個人只能也加 `!important`。先查清楚你輸在哪一關，通常是特異性或 layer。
2. **導入 layer 時只包一半**：沒包進去的舊樣式會突然贏過全部新樣式。先把舊的整包放進最低的 layer，再開始寫新的。
3. **用 `!important` 當 layer 的後門**：兩邊都加的時候，順序是反的，最底層贏。
4. **在巢狀外層併寫不相干的選擇器**：`#sidebar, .card { … }` 裡面的每條規則都背著 id 的分數。
5. **樣式只在開發環境看過**：順序和切割在正式版才定案，`light-dark()` 之類的新語法也會被改寫。外觀的測試要跑打包後的版本。
6. **用 `className` 拼接覆寫元件樣式**：`` `${css.button} ${className}` `` 誰贏由樣式表決定。要讓外面能改，就把預設放在較低的 layer，或明確開放一個變數。

## 進階：再往深一層

### React 自己的 `<style>`

React 19 起，在元件裡渲染 `<style href="…" precedence="…">`，它會搬進 `<head>`，相同的 `href` 只留一份；換成外部樣式表的 `<link>`，還會等檔案載入完才顯示內容。`precedence` 決定排在誰前面，沒有名單可寫，先遇到的排前面。

它不需要任何 hook，所以 Server Component 裡也能寫，替函式庫作者省掉收集樣式的工作。上面的實驗說明它的界線：樣式留下來之後，移除元件也不保證清掉，拿來放連續變化的值照樣累積出六十條。

### CSP 會擋什麼

嚴格的內容安全政策會限制行內樣式。伺服器輸出的 HTML 裡寫著 `style="…"`，和執行期插入的 `<style>`，都可能被擋下；React 在瀏覽器裡更新 `style` 走的是 DOM 屬性，不受影響。執行期方案要能傳入 nonce。[Ch 41](./41-frontend-security.md) 會實際開啟一份政策來看。

### 特異性不是十進位

「id 100 分、class 10 分、標籤 1 分」的算法是錯的。它是三個分開的數字，從左邊比起，十一個 class 也贏不了一個 id。

## 動手練習

1. **預測再驗證**。在 `cascade.ts` 的 `CASES` 加一題：`@layer a { .t { color: red } } @layer b { .t { color: blue } }`，前面**沒有**名單。誰贏？再把兩段對調呢？

   <details>
   <summary>參考解答</summary>

   第一種是藍，對調後是紅。沒有名單時，layer 的高低依第一次出現的先後，後出現的比較高。所以沒有寫名單的 layer，仍然會被 `import` 順序左右，延後載入的樣式還會拿到比較高的位階。

   </details>

2. **修好深色模式**。`form.css` 的紅色在深色下只有 2.72:1。把修正放進你自己的 overlay，讓 `board.ts` 的深色檢查變成 0 處。

   <details>
   <summary>參考解答</summary>

   在 `style.css` 加 `--danger: light-dark(#b3261e, #ffb4ab)`，`form.css` 的兩處改成 `var(--danger)`。改完 `board.ts` 最後一項會變紅，因為它預期抓得到一處，要一起改成 `bad.length === 0`。

   這個修正不能只看錯誤文字。輸入框的紅色外框也要跟著換，它適用的是 3:1 的門檻，axe 的 `color-contrast` 規則不檢查外框。

   </details>

3. **找出問題**。一位同事的元件：

   ```tsx
   const Tag = ({ color, children }: { color: string; children: ReactNode }) =>
     <span className={`tag tag-${color}`}>{children}</span>;
   ```

   ```css
   .tag { background: gray; }
   .tag-red { background: red; }
   ```

   現在可以動。說出兩種會讓它壞掉的未來修改，以及一種不用改 CSS 檔就能重現的方法。

   <details>
   <summary>參考解答</summary>

   - 兩條規則拆到不同檔案，之後 `import` 被排序：灰色蓋過紅色。
   - 改用 utility class：`tag-${color}` 是執行時才組出來的字串，掃描原始碼的工具看不到完整名稱，不會產生那條規則。Tailwind 文件明白要求 class 名稱在原始碼裡必須完整。
   - `color` 的型別是 `string`，傳 `"rde"` 不會報錯，只會變灰。改成 `"red" | "blue"` 就能擋住。

   重現：在任何較晚載入的樣式裡再寫一條 `.tag { background: gray }`。

   </details>

## 本章重點整理

- 層疊依序比位階、特異性、遠近、先後，在哪一關分出高下就停在哪一關。
- 沒有 layer 的規則贏過所有 layer；加上 `!important` 之後順序相反。
- 撞名和順序是兩種病。CSS Modules 治前者，`@layer` 治後者。
- 執行期插入規則，成本隨頁面大小成長；連續變化的值用 `style` 屬性或自訂屬性。
- 打包工具會改寫 CSS，主題切換與順序要在正式版上驗證。

## 自我檢核

- [ ] 能說出一條樣式沒生效時，依序要檢查哪四關
- [ ] 能解釋為什麼自動排序 `import` 會改變顏色，以及哪一種寫法不受影響
- [ ] 能判斷一個值該放 CSS 檔、`style` 屬性還是自訂屬性
- [ ] 能說明 `useInsertionEffect` 解決了什麼、沒有解決什麼
- [ ] 有人說「我們用了 CSS Modules，不會有樣式衝突」，能舉出一個反例

## 延伸閱讀

- **[Introduction to the CSS cascade](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Introduction)** — MDN
  - **讀哪裡**：「Cascading order」的兩張表，第二張包含 layer 與 `style` 屬性
  - **學到什麼**：本章沒提的兩種來源，動畫與轉場排在哪裡；[Ch 23](./23-animation.md) 會用到
  - **前提知識**：做完十一題
- **[Cascade layers](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics/Cascade_layers)** — MDN
  - **讀哪裡**：從「Creating cascade layers」開始，含匯入第三方樣式的寫法
  - **學到什麼**：巢狀 layer、匿名 layer，以及導入既有專案的順序
  - **前提知識**：知道特異性
- **[useInsertionEffect](https://react.dev/reference/react/useInsertionEffect)** — React 官方文件
  - **讀哪裡**：「Injecting dynamic styles from CSS-in-JS libraries」與底下的 Deep Dive
  - **學到什麼**：React 團隊對執行期樣式的正式立場與理由
  - **前提知識**：[Ch 15](./15-render-and-commit.md) 的提交與 effect
- **[Styling with utility classes](https://tailwindcss.com/docs/styling-with-utility-classes)** — Tailwind CSS 官方文件
  - **讀哪裡**：「Why not just use inline styles?」與「Managing style conflicts」
  - **學到什麼**：utility 寫法的完整主張，以及它自己承認的限制
  - **前提知識**：無

樣式有了界線，元件本身的界線還沒談。同一顆按鈕，要讓別人改到什麼程度？開一個 `className` 給外面，算是彈性還是漏洞？

→ [Ch 20 — 元件設計：組合、控制權與介面](./20-component-design.md)
