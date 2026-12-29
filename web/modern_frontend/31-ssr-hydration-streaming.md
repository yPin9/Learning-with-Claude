# Ch 31 — SSR、水合與串流

> **目標**：能用真的 React 做出伺服器端渲染的頁面，說明水合在比對什麼、早到的操作會怎樣，並判斷一個頁面該不該付這筆成本。

> **環境**：`lab/ch31/`、React 19.3.1（沒有特別註明的都是正式版）、Node 26、Chromium 161。秒數來自模擬的慢網路，你的數字會不同；順序、次數與「有沒有補做」可以重現。

## 為什麼需要這個？

Kevin 在計程車上打開同事貼來的連結，想知道今天哪一間空著。手機先下載一份幾乎空白的 HTML，再下載 JavaScript，執行，然後才去要資料。要看的明明是三行字，卻要等一整個應用程式先開機。

[Ch 2](./02-browser-rendering.md) 看過原因：單頁應用的 `#root` 是空的，第一個 API 請求要等程式下載完才送得出去。解法聽起來直接：既然元件是函式，為什麼不在伺服器上先執行一次，把結果當成 HTML 送出去？

這就是伺服器端渲染（server-side rendering，SSR）。[ux_leadership Ch 27](../../product/ux_leadership/27-frontend-architecture-ux.md) 從使用者的角度比較過 CSR、SSR、島嶼的取捨，並指出 SSR 會留下一段「看得到、按不動」的空窗。那邊用模擬的方式量，這一章換成真的 React，看三件那邊沒有回答的事：空窗裡到底發生什麼、兩邊算出不同結果時怎麼辦，以及慢的資料能不能不要拖累快的。

實驗用的頁面是一塊唯讀的「會議室看板」：今天各會議室的預約（查詢 0.1 秒）、一個搜尋框，和整週的使用率統計（假設查詢要 2.5 秒）。

## 先建立直覺

你搬新家，搬家公司按平面圖先把家具擺好。你帶著**同一張平面圖**進門點收，一間一間對，確認沙發在該在的位置，順手把遙控器配對好。

- 擺家具是伺服器產生 HTML。人還沒進門，從窗外就看得到完整的客廳。
- 點收配對是**水合**（hydration）。沒點收之前，燈看起來是燈，按開關不會亮。
- 平面圖版本不同就麻煩了。牆壁顏色不對，你多半不會發現，也不會重漆；家具位置不對，整間要搬空重來。
- 訂製的櫃子還沒做好，就先放一塊「稍後送達」的牌子，其他家具照常進場。這是**串流**（streaming）。

```
伺服器： 元件＋資料 ──執行──▶ HTML ───────────────▶ 看得到
瀏覽器： 元件＋資料 ──再執行一次──▶ 和 HTML 對照 ──▶ 接上事件，能操作
         └── 兩邊必須相同 ──┘
```

類比失準的地方：家具沒點收也能坐。網頁也有一部分是這樣，`<a>` 連結和原生表單在程式到達之前就能用，因為它們的行為寫在瀏覽器裡。

## 從一次失敗開始：把 v1 丟給 renderToString

`react-dom/server` 的 `renderToString` 收一個元素，回傳 HTML 字串。拿排程板 v1 試：

```ts
const html = renderToString(createElement(App));
```

```bash
node ch31/first.ts
```

```text
[v1 直接 renderToString] 標題 1 個、會議室 0 列、預約 0 筆
```

沒有錯誤，也沒有內容。v1 的資料是在 effect 裡抓的，而 effect 的工作是和瀏覽器裡的外部系統同步（[Ch 17](./17-effects.md)），伺服器上沒有畫面可以提交，**effect 一律不執行**。伺服器得到的是每個 state 的初始值，也就是空陣列。

所以「加上 SSR」的主要工作不在呼叫哪支函式，在於把資料改成**渲染之前就準備好**，從外面傳進來：

```tsx
export function Document({ board, loadUsage }: { board: Board; loadUsage: LoadUsage }) {
  return (
    <html lang="zh-Hant-TW">
      <head>
        <meta charSet="utf-8" />
        <title>會議室看板</title>
      </head>
      <body>
        <Page board={board} loadUsage={loadUsage} />
        <Data id="board-data" value={board} />
      </body>
    </html>
  );
}
```

整份文件都由 React 產生，這是官方建議的寫法。最後那行 `<Data>` 把同一份資料也寫進 HTML，因為瀏覽器要用它再算一次。瀏覽器端的進入點把資料讀回來，用同一個元件水合：

```tsx
hydrateRoot(document, <Document board={read<Board>("board-data")} loadUsage={loadUsage} />);
```

`createRoot` 會清掉容器、從零建立 DOM；`hydrateRoot` 假設 DOM 已經在那裡，做的是認領。

## 核心：同一頁的四種送法

使用率要算 2.5 秒。`renderToString` 不會等：

```text
[renderToString，使用率還沒算好]
<ul id="rooms"><li>Taipei<!-- -->：<!-- -->16:30–18:00 供應商來訪</li>…
<!--$!--><template></template><p id="wait">本週使用率計算中…</p><!--/$-->
```

遇到 Suspense 還在等待，它留下等待畫面就結束，剩下的交給瀏覽器。那些 HTML 註解是 React 的記號：`<!-- -->` 隔開相鄰的兩段文字，水合時才知道原本是兩個；`<!--$!-->` 表示這個邊界在伺服器沒有完成。壓縮 HTML 的工具如果把註解刪掉，水合就對不起來。

`renderToPipeableStream` 可以分段送：

```ts
const usage = getUsage();                    // 兩件查詢同時開始
const board = await getBoard("2026-12-02");  // 快的先等
const { pipe } = renderToPipeableStream(page(board, () => usage), {
  bootstrapModules: [src],
  onShellReady() {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    pipe(res);
  },
  onShellError: failed,
});
```

`usage` 是還沒完成的 Promise，元件用 `use(usage)` 讀它，外面包著 `<Suspense>`。所有 Suspense 邊界以外的部分叫**外殼**（shell），外殼算好就先送。

> **語法速讀**：`use(promise)` 讀取 Promise 的結果，還沒好就讓最近的 Suspense 顯示等待畫面，細節在 [Ch 28](./28-suspense-concurrency.md)。`pipe(res)` 把產生的內容接到 HTTP 回應，有一段就送一段。

```text
[renderToPipeableStream，同一頁]
第 1 段（馬上）：標題、會議室、「計算中」
第 2 段（使用率算好之後）：使用率、換上去的指令
  <div hidden id="S:0"><section><h2>本週使用率</h2><ul id="usage">…
  …$RC("B:0","S:0")</script>
第 3 段（使用率算好之後）：</body></html>
```

第二段是一塊藏起來的 `<div>`，加上一小段內嵌的 JavaScript，把 `S:0` 的內容搬到等待畫面 `B:0` 的位置。這段搬移不靠你的程式，React 還沒下載完也會執行。慢的內容可以晚到、順序可以對調，靠的就是這個機制。代價是頁面裡有內嵌腳本，上了嚴格的 CSP 就要給 nonce（[Ch 41](./41-frontend-security.md)）。

四種送法在同一條慢網路上（往返 150 毫秒、每秒 200 kB）的結果：

```bash
node ch31/timeline.ts
```

```text
｜第一個位元組｜看得到會議室｜看得到使用率｜能操作
CSR｜0.2 秒｜1.6 秒｜4.0 秒｜1.6 秒
SSR，全部等齊｜2.5 秒｜2.6 秒｜2.6 秒｜3.9 秒
串流｜0.2 秒｜0.2 秒｜2.5 秒｜1.5 秒
串流，腳本寫在 head｜0.2 秒｜0.2 秒｜2.5 秒｜2.5 秒
JavaScript（未壓縮）220 kB
```

- **等齊再送的 SSR 比 CSR 還糟**。會議室早在 0.1 秒就查好了，卻陪著使用率等到 2.5 秒；JavaScript 也要等 HTML 到了才開始下載。伺服器端渲染沒有讓慢查詢變快，它讓慢查詢擋在最前面。
- **串流讓兩件事脫鉤**。會議室 0.2 秒出現，JavaScript 同時下載，使用率晚到也不影響搜尋框。
- **空窗沒有消失**。串流版從 0.2 秒看得到，到 1.5 秒才能操作，中間 1.3 秒是下載 220 kB 的時間，和 CSR 幾乎同時能用。要縮短它得少送程式，那是 [Ch 32](./32-server-components.md) 和 [Ch 35](./35-code-splitting.md) 的事。

### 最後一列差在一個屬性

第三列和第四列送的內容一樣，差別是 `<script type="module">` 的寫法。模組腳本預設會等整份文件解析完才執行，而串流的 `</body></html>` 在第三段才出現，於是最慢的那個查詢又決定了何時能操作。`bootstrapModules` 產生的標籤帶有 `async`，下載完就跑。

把 React 的輸出塞進手寫 HTML 樣板的專案，常常踩到這個。症狀是「加了串流之後，畫面變快了，按鈕卻沒有」。

## 水合在比對什麼

水合時 React 照常執行元件，但走到一個 `<li>` 時不建立新的，而是看現有 DOM 的下一個節點是不是 `<li>`、文字一不一樣。對得上就認領，掛到 fiber 上；事件本來就統一註冊在根節點，認領完就通了。

對不上會怎樣，要看是哪一種對不上。實驗讓伺服器在台北，瀏覽器在洛杉磯、螢幕很窄，每個例子旁邊都放幾個無辜的元素，看它們有沒有被牽連：

```bash
node ch31/mismatch.ts production
```

```text
[production]｜HTML 裡｜水合之後｜沿用的元素｜回報
沒指定時區｜12月2日｜12月1日｜0/6｜復原 1 次
　同上，外面包 Suspense｜12月2日｜12月1日｜5/6｜復原 1 次
　修：timeZone｜12月2日｜12月2日｜6/6｜沒有
　只關掉警告｜12月2日｜12月2日｜6/6｜沒有
亂數屬性｜欄位 f-亂數｜欄位 f-亂數｜6/6｜沒有
　修：useId｜欄位 _R_3_｜欄位 _R_3_｜6/6｜沒有
依寬度給 class｜清單 wide｜清單 wide｜6/6｜沒有
　修：伺服器快照｜清單 wide｜清單 narrow｜6/6｜沒有
typeof window｜沒有草稿｜帶投影片｜0/6｜復原 1 次
　修：use(browser())｜草稿讀取中｜帶投影片｜5/6｜沒有
<p> 裡放 <div>｜空檔｜空檔｜0/8｜復原 1 次
時區那一列的訊息：Minified React error #418
```

**文字或結構不同：整塊丟掉重做。** 一個日期差了一天，六個元素一個都沒留下。React 放棄伺服器的 HTML，從最近的 Suspense 邊界（沒有就從根）改用瀏覽器重新渲染。使用者會看到內容跳一下，打到一半的字和捲動位置也可能不見。包一層 Suspense，損失就限制在裡面。

**屬性不同：什麼都不做。** 看「依寬度給 class」：螢幕是窄的，畫面停在 `wide`，沒有任何回報。React 為了速度不修補屬性差異，官方文件也寫明不保證。同一個例子用開發版跑，會在主控台說：

```text
亂數那一列的訊息：A tree hydrated but some attributes of the server rendered HTML didn't match the client properties
```

這是全表最容易漏掉的一種：**正式版安靜地錯著**，要等到下一次這個 class 的值真的改變才會修正。所以開發時的水合警告要當成錯誤，在測試裡設成失敗，不要等使用者回報。

**`<p>` 裡放 `<div>`** 是另一條路。程式兩邊一致，但 HTML 解析器不允許這種巢狀，自己把 `<p>` 提早關掉（[Ch 2](./02-browser-rendering.md)），DOM 就和 React 以為的不同。

### 四種修法，對應四種原因

| 不一致的來源 | 修法 | 代價 |
|---|---|---|
| 時區、語言、伺服器設定 | 明確寫出 `timeZone` 與語言，兩邊算同一個答案 | 要先決定「該用誰的時區」，那是產品問題（[Ch 24](./24-internationalization.md)） |
| 亂數、`Date.now()` | `useId`；或在伺服器算好，當資料傳下去 | 無 |
| 瀏覽器才知道的值，但有合理的預設 | `useSyncExternalStore` 的第三個參數 | 先出現預設值，再換成真的，會閃一次 |
| 瀏覽器才有，伺服器完全不知道 | `use(browser())` 配 Suspense | HTML 裡是等待畫面 |

第三種的寫法：

```tsx
const isNarrow = useSyncExternalStore(
  (changed) => { addEventListener("resize", changed); return () => removeEventListener("resize", changed); },
  () => innerWidth < 600,
  () => false, // 伺服器快照：水合時也先用這個值，所以一定對得上
);
```

第四種在 19.3 才有：

```tsx
function Draft() {
  use(browser("草稿存在 localStorage"));
  return <b>{localStorage.getItem("draft")}</b>;
}
```

`browser()` 讓伺服器在這裡停下、留下等待畫面，到了瀏覽器就當作沒這行。它取代兩種舊寫法：`typeof window === "undefined"` 的分支（就是表中整塊重做的那個），以及「先 `useState(false)`，在 effect 裡設成 true」，後者沒有錯，但每個元件都要多渲染一次。

排版類的差異先別急著動用這些工具。依寬度換 class 這件事，CSS 的 media query 或 container query 在 HTML 一到就生效，不必等 JavaScript。

表中還有一列「只關掉警告」。`suppressHydrationWarning` 做到的正如其名：警告沒了，洛杉磯的使用者看到的仍是伺服器算的 12 月 2 日。它適合「不一樣也沒關係」的內容，例如頁面產生的時刻，不能拿來修錯。

## 把資料放進 HTML，也是一個注入點

水合要用同一份資料，所以伺服器把 JSON 寫進 `<script type="application/json">`。會議主旨是使用者填的，假設有人填了：

```text
週會</script><script>globalThis.hacked = true</script>
```

`JSON.stringify` 只處理引號與反斜線。瀏覽器解析 `<script>` 時根本不懂 JSON，看到 `</script>` 就結束，後面的變成新的標籤。五種寫法實測：

```bash
node ch31/inject.ts
```

```text
被執行｜字串樣板直接串接｜解析失敗
被執行｜dangerouslySetInnerHTML＋JSON.stringify｜解析失敗
安全　｜dangerouslySetInnerHTML＋safeJson｜資料完整
安全　｜當成 <script> 的 children｜資料完整
安全　｜bootstrapScriptContent｜資料完整
```

前兩種的 `type="application/json"` 沒有保護作用，因為被執行的是後面那個新標籤。這是儲存型 XSS：一個人填主旨，所有打開看板的人都中。`safeJson` 一行就夠：

```ts
export const safeJson = (value: unknown): string => JSON.stringify(value).replaceAll("<", "\\u003c");
```

`\u003c` 在 JSON 裡就是 `<`，讀回來一字不差；HTML 解析器看到的則是六個普通字元。React 自己也處理了後兩種：在 `script` 標籤的 children 與 `bootstrapScriptContent` 裡，它把 `script` 的 `s` 換成 `\u0073`。審查 SSR 程式時，搜尋 `JSON.stringify` 出現在 HTML 樣板或 `dangerouslySetInnerHTML` 附近的地方，逐一確認有跳脫。

另一個同樣要緊的問題：這份 JSON 任何人按右鍵「檢視原始碼」都看得到。放進去的每個欄位都等於公開，見 [Ch 33](./33-server-functions-security.md)。

## 底層機制：空窗裡的操作去了哪裡

使用者不會等水合完才動手。`ch31/replay.ts` 在兩個時機做六種動作，之後才讓程式到達，看有沒有人補做：

```bash
node ch31/replay.ts
```

```text
動作｜整包 JavaScript 沒到｜外殼已水合，這一塊沒到
點按鈕｜消失｜消失
打字 to｜消失（輸入框「to」、state「」）｜消失（輸入框「to」、state「」）
滑鼠移進來｜消失｜補做了
焦點移進來｜消失｜補做了
表單 onSubmit｜整頁重新載入｜整頁重新載入
表單 action｜補做了｜補做了
```

React 18 剛設計時的介紹文章說點擊會被記下來重播，網路上很多說明還停在那裡。作者在 2022 年 4 月補註：多數情況的重播已經拿掉了。19.3.1 的實測與原始碼一致：會排隊補做的只有 `focusin`、`mouseover`、`pointerover`、`dragenter` 這類「現在停在哪裡」的事件。這樣取捨說得通（以下是我的解讀）：補做一次停留沒有副作用，補做三秒前的點擊，畫面可能已經換了，會按到別的東西。

三個實務結論：

- **打字那一列最陰險**。輸入框裡有 `to`，state 是空字串，清單沒有篩選。使用者看到字在那裡，會以為搜尋壞了，再打一個字才恢復正常。搜尋框這種一進來就會用的欄位，可以在掛載後讀一次 DOM 的值補進 state，或做成原生 GET 表單，沒有 JavaScript 也能送。
- **`onSubmit` 會變成整頁重新載入**。程式還沒到，沒有人呼叫 `preventDefault`，瀏覽器照原本的規矩送出，填的內容跟著不見。
- **`<form action={函式}>` 是例外**。React 在 HTML 裡附了一小段腳本，專門攔下早到的送出並記住內容，水合後補做。[Ch 21](./21-forms.md) 的表單寫法在 SSR 頁面因此多一個理由。

### 選擇性水合：點哪裡，先做哪裡

上面測的是程式**還沒到**。程式到了、只是還沒輪到，情況不同。三塊內容各要算 0.3 秒，依序水合：

```bash
node ch31/selective.ts
```

```text
沒有人點：甲 可以操作 → 乙 可以操作 → 丙 可以操作
馬上點丙：丙 可以操作 → 丙 收到點擊 → 甲 可以操作 → 乙 可以操作
```

點丙的當下，React 插隊把丙同步水合完，然後讓**同一次點擊**照常送達。沒有記錄、沒有重播，是在事件發送的途中把程式接上。這種**選擇性水合**以 Suspense 邊界為單位，沒有邊界的頁面是一整塊，要等全部算完才能操作。邊界在這裡同時決定三件事：先送什麼、壞了丟多少、誰能插隊。

## 伺服器端會出的錯

瀏覽器裡的程式壞了，影響一個人。伺服器上的程式壞了，影響所有人，而且狀態碼送出去就收不回來。

```bash
node ch31/failures.ts
```

```text
外殼出錯｜HTTP 500｜onError：會議室資料壞了｜最後看到「現在打不開，請稍後再試」
慢的那塊出錯｜HTTP 200｜onError：統計服務沒回應｜最後看到「Taipei 7%」
慢的那塊逾時｜HTTP 200｜onBrowserBailout：使用率超過 0.4 秒｜最後看到「Taipei 7%」
模組變數：怡君收到 <p>你好，Kevin</p>，Kevin 收到 <p>你好，Kevin</p>
用 props：怡君收到 <p>你好，怡君</p>，Kevin 收到 <p>你好，Kevin</p>
```

**外殼出錯**時一個位元組都還沒送，`onShellError` 可以改回 500 和一份備用頁面。**外殼之後**才出錯，200 已經送出，React 留下等待畫面，由瀏覽器再試一次；這裡瀏覽器自己去抓 `/api/usage`，救回來了。監控如果只看 HTTP 狀態碼，會漏掉第二種，所以 `onError` 要接到記錄系統。

放在外殼裡的東西，等於宣告「沒有它，這頁就不成立」。今天的預約該在外殼裡，使用率不該。

**逾時**要自己設。React 會一直等到 Promise 有結果，連線就一直佔著：

```ts
const timer = setTimeout(() => abort(browser("使用率超過 0.4 秒")), 400);
res.on("close", () => { clearTimeout(timer); abort(); });
```

用 `browser()` 當中止的理由，React 就知道這是「交給瀏覽器做」，不算錯誤，兩端都不會回報成當機。第二行處理使用者提早離開：沒人在看的頁面，不必繼續算。

**最後兩行是資安事件。** 怡君的頁面印出 Kevin 的名字。程式長這樣：

```ts
let current = "";           // 模組變數
current = name;             // 怡君的請求寫入
await queryDatabase();      // 等待期間，Kevin 的請求也寫入
return renderToString(…);   // 怡君這邊讀到 Kevin
```

瀏覽器裡一個模組只服務一個人，這樣寫沒事。伺服器上模組只執行一次（[Ch 5](./05-modules.md)），變數由所有請求共用。開發時一次只有一個人，永遠測不出來。把純前端的程式搬上伺服器時，模組層級的 `let`、`new Map()`、`new QueryClient()`、全域 store 都要改成每個請求建一份。

## 對比與取捨

| 做法 | 第一眼 | 能操作 | 維運 | 適合 |
|---|---|---|---|---|
| CSR，靜態檔案 | 等程式加資料 | 和看到同時 | 放檔案就好 | 登入後長時間開著的工具 |
| 建置時產生 HTML | 最快 | 等水合 | 放檔案，內容改了要重建 | 內容對每個人相同、不常變 |
| SSR 等齊 | 等最慢的查詢 | 再等水合 | 要顧伺服器 | 所有查詢都快；給爬蟲的版本 |
| SSR 串流 | 等外殼 | 不必等慢的那塊 | 要顧伺服器，中間的代理不能緩衝 | 有快有慢的資料 |
| 後端樣板＋少量腳本 | 最快 | 原生元件立即可用 | 用現有的後端 | 以閱讀為主、互動很少 |

兩個常見的理由值得多問一句。

**「為了 SEO」。** Google 的文件說明它會執行 JavaScript：頁面先進渲染佇列，可能停幾秒，也可能更久，之後用渲染完的結果建立索引。同一份文件也說伺服器端或預先渲染仍是好主意，因為對使用者和爬蟲都更快，而且不是所有爬蟲都會執行 JavaScript。所以 SSR 有幫助，理由是速度和其他爬蟲；它不會讓沒有內容的頁面排名變好。需要登入的畫面，爬蟲根本進不來。

**「首頁比較快」。** 上面的表已經示範，等齊的 SSR 可以比 CSR 慢。先問這一頁最慢的查詢是哪個、放在外殼裡還是外殼外。

排程板維持靜態檔案。怡君早上打開一次、開一整天，SSR 省下的一秒左右每天發生一次，換來一台要值班的伺服器。會改變決定的條件是：出現一個不必登入、每次都從外部連結點進來的頁面，例如公開的會議室介紹，[練習 F](./practice-f-rendering-strategy.md) 會處理它。

## PO 與 CTO 怎麼用這一章

**PO**：看到「頁面載入時間」的報告，問清楚是哪一個時刻。看得到、能操作、全部到齊是三個數字，上面那張表裡，同一版可以是 0.2、1.5 和 2.5 秒。規格也多一項要決定：慢的那塊還沒來時，等待畫面寫什麼、佔多高？沒決定的話，內容到達時會把下面的東西推開，剛好讓人按錯。

**CTO**：採用 SSR 等於把前端程式搬進有共用記憶體、有逾時、有登入身分的環境。評審時至少問四題：每個請求的資料放在哪裡，有沒有模組層級的狀態？每個外部呼叫的逾時是多少？外殼之後的錯誤送到哪裡？反向代理有沒有開著緩衝？最後一題常被忽略，nginx 的 `proxy_buffering` 預設就是開的，它可能把分段送出的回應收齊才轉送（本課沒有架 nginx 實測）。

## 踩雷集錦

1. **快取整頁 HTML 卻忘了裡面有人名**：HTML 帶著登入者的資料，被 CDN 或反向代理存起來，下一個人就拿到別人的頁面。含個人資料的回應設 `Cache-Control: private, no-store`；想快取就只快取對所有人都相同的外殼。
2. **快取的 HTML 指向已經刪掉的檔案**：JavaScript 檔名帶雜湊，部署後舊檔消失，舊 HTML 仍要求它，頁面看得到、永遠按不動。舊檔要保留到所有 HTML 快取過期之後。
3. **`typeof window` 分支寫在渲染裡**：它讓兩邊「合法地」算出不同結果，然後整塊重做。放在事件處理函式或 effect 裡沒有問題，放在回傳的 JSX 裡就是不一致。
4. **看到水合警告就加 `suppressHydrationWarning`**：錯的值會留在畫面上，而且只往下一層有效，再深的元素照樣出錯。
5. **瀏覽器擴充功能造成的警告**：翻譯、密碼管理這類擴充功能會在水合前改動 DOM。回報裡出現重現不了的不一致時，先用無痕視窗排除。
6. **在 `onShellReady` 之前依序 `await` 每個查詢**：三個各 0.2 秒的查詢排成一列就是 0.6 秒。互相獨立的先全部開始，再等外殼需要的那幾個。

## 進階：再往深一層

### 先做一半，之後再補

外殼對每個人都一樣、只有一小塊因人而異時，還可以拆成兩次：建置時用 `prerender` 產生外殼並存起來，請求進來時用 `resumeToPipeableStream` 從中斷處接著算。React 19.2 起提供這組 API，Next.js 的 Cache Components 把它包成功能（Next.js 本課未實測）。外殼可以放在 CDN，等於第一眼是靜態檔案的速度，個人化的部分仍然即時。代價是多一種要管理版本的產物：存起來的半成品和目前的程式必須是同一版。

### 爬蟲要不要拿到等齊的版本

`onShellReady` 換成 `onAllReady`，同一份程式就會等到全部完成才送。官方文件建議可以對爬蟲這樣做，也提醒爬蟲要等最慢的查詢。實作時用標頭判斷對方是不是爬蟲；差別限於「分段或一次給」，內容必須和一般人看到的相同，否則可能被搜尋引擎當成偽裝（cloaking）。

### 水合要付的時間

本章量到的空窗大多是下載。頁面元素多的時候，水合本身的運算也會佔住主執行緒：所有元件重跑一次、逐一比對。它的長度跟元件數量走，和「有沒有互動」無關，一千列純文字也要整個走過。這是 Server Components 的出發點：不會互動的部分，何必送程式過去再算一次。

## 動手練習

1. **先預測**：把 `ch31/ssr.ts` 的 `WAIT.usage` 改成 300，四種送法的四個數字各會怎麼變？「等齊」和「串流」還差多少？改完執行 `node ch31/timeline.ts`，做完改回來。

   <details>
   <summary>參考解答</summary>

   等齊的版本降到約 0.4 秒就看得到全部，和串流差不到 0.3 秒；四種裡能操作的時間變得很接近，因為大家都在等同一包 JavaScript。`timeline.ts` 結尾的檢查可能會說順序不同，因為「腳本寫在 head」的懲罰只剩幾百毫秒，被下載時間蓋過。

   結論：串流的價值取決於「最快的查詢」和「最慢的查詢」差多少。全部都快時，等齊比較單純。

   </details>

2. **修搜尋框**。讓水合前打的字在水合後生效。改 `ch31/replay/src/App.tsx` 的 `#type`，再跑 `node ch31/replay.ts` 看第二列。

   <details>
   <summary>參考解答</summary>

   ```tsx
   const box = useRef<HTMLInputElement>(null);
   useEffect(() => {
     const early = box.current?.value ?? "";
     if (early) setQuery(early); // 水合前就打好的字，只有 DOM 知道
   }, []);
   ```

   加上 `ref={box}`。這是 effect 的正當用途：和 React 以外的東西（使用者已經改過的 DOM）同步一次。第二列的 state 會變成「to」，但腳本仍寫「消失」，因為 `onChange` 沒有被呼叫；如果你在 `onChange` 裡還做了別的事，例如送出查詢，也要一併補上。

   </details>

3. **審查**。同事想讓看板顯示「3 分鐘前更新」，寫了這段。指出問題並給兩種改法：

   ```tsx
   function Updated({ at }: { at: number }) {
     return <p suppressHydrationWarning>{Math.round((Date.now() - at) / 60000)} 分鐘前更新</p>;
   }
   ```

   <details>
   <summary>參考解答</summary>

   `Date.now()` 兩邊不同，警告又被關掉了，所以畫面會停在伺服器算的數字，而且之後不會自己增加。HTML 若被快取一小時，每個人看到的都是一小時前的「3 分鐘前」。

   改法一：顯示絕對時間「14:05 更新」，兩邊相同，快取了也不會說謊。改法二：真的要相對時間，就把「現在」做成外部 store（每分鐘通知一次），用 `useSyncExternalStore`，伺服器快照回傳 `at`，水合後才開始計算。先選第一種。

   </details>

## 本章重點整理

- SSR 是把元件在伺服器執行一次、在瀏覽器再執行一次；effect 不在伺服器執行，資料要在渲染前備好並隨 HTML 送達。
- 串流讓慢的資料不拖累快的；Suspense 邊界決定先送什麼、不一致時丟多少、誰能插隊水合。
- 文字與結構不一致會整塊重做，屬性不一致在正式版不會回報也不會修。
- 水合前的點擊與打字會消失，`<form action>` 會補做。
- 伺服器上的模組變數由所有人共用。

## 自我檢核

- [ ] 能說明為什麼 v1 丟進 `renderToString` 得到的是空板子
- [ ] 看到「串流之後按鈕反而慢」，知道先查腳本標籤的哪個屬性
- [ ] 給一個不一致的例子，能判斷它會整塊重做還是安靜地錯，並選出修法
- [ ] 能解釋 `JSON.stringify` 為什麼擋不住 `</script>`
- [ ] 能替一個頁面說出哪些資料該在外殼裡，並指出這個頁面是否根本不需要 SSR

## 延伸閱讀

- **[hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot)** — React 官方文件
  - **讀哪裡**：「Caveats」與「Handling different client and server content」
  - **學到什麼**：官方對不一致承諾到哪裡，本章的表是它的實測版
  - **前提知識**：讀完本章
- **[renderToPipeableStream](https://react.dev/reference/react-dom/server/renderToPipeableStream)** — React 官方文件
  - **讀哪裡**：「Specifying what goes into the shell」到「Setting the status code」
  - **學到什麼**：外殼、錯誤與狀態碼的完整範例
  - **前提知識**：寫過 Node 的 HTTP 伺服器
- **[browser](https://react.dev/reference/react-dom/browser)** — React 官方文件
  - **讀哪裡**：整頁；「Conditionally rendering on the server」可以做出「有預設值就用、沒有才延後」的 hook
  - **學到什麼**：取代 `typeof window` 的正式做法，以及怎麼監測有多少內容退到瀏覽器
  - **前提知識**：Suspense 的基本用法
- **[New Suspense SSR Architecture in React 18](https://github.com/reactwg/react-18/discussions/37)** — Dan Abramov（2021）
  - **讀哪裡**：正文的圖解；關於事件重播的段落要配合作者 2022 年 4 月的補註讀
  - **學到什麼**：串流與選擇性水合當初要解決的三個「全部做完才能開始」
  - **前提知識**：讀完本章，才分得出哪些描述已經過時
- **[Understand the JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)** — Google Search Central（2026-03-04 更新）
  - **讀哪裡**：開頭「How Google processes JavaScript」
  - **學到什麼**：討論「為了 SEO 要做 SSR」時可以引用的原文
  - **前提知識**：無

水合要求瀏覽器把整頁再算一次，連不會互動的部分也不例外。下一章看另一條路：有些元件從頭到尾不離開伺服器。

→ [Ch 32 — Server Components：程式碼留在伺服器](./32-server-components.md)
