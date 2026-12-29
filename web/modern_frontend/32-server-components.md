# Ch 32 — Server Components：程式碼留在伺服器

> **目標**：能逐行讀懂伺服器傳給瀏覽器的 Flight 內容，說出每個檔案在哪一邊執行，並用量測判斷一個 app 用 Server Components 划不划算。

> **環境**：`lab/ch32/`、React 19.3.1、@vitejs/plugin-rsc 0.5.41（0.x 版，介面仍會變）、Chromium 161。沒有特別註明的輸出來自正式版。本章用 `lab/tools/rsc/` 的迷你框架，三個進入點合起來約 80 行；Next.js 等正式框架沒有安裝，提到時依官方文件，未實測。

## 為什麼需要這個？

排程板右上角的「使用率報表」是一段純計算：吃預約清單，吐出三行文字。它用 zod 檢查輸入，所以每個打開首頁的人都要多下載 22 kB（[Ch 1](./01-one-click-overview.md)），算出來的結果卻不會互動。

[Ch 31](./31-ssr-hydration-streaming.md) 的 SSR 救不了這件事。SSR 在伺服器先算一次，但瀏覽器還要再算一次才能水合，所以報表的程式照送、zod 照送、原始資料也照送。同一件事做兩次，為的是一塊不會動的文字。

換個問法：如果某個元件從頭到尾沒有 state、沒有事件、不碰瀏覽器 API，它的**程式碼**有什麼理由離開伺服器？

**React Server Components**（RSC）的回答是：讓這種元件只在伺服器執行，把執行**結果**送過去。順帶解決另一個問題：既然在伺服器執行，它可以直接讀資料庫，不必為了自己的畫面先開一支 API。

## 先建立直覺

一家印刷廠接了展場的案子。牆上大部分是海報，有幾個位置要裝會動的互動裝置。

廠裡的排版軟體、字型、客戶名單都留在廠內，寄出去的箱子裡有三樣東西：

- 印好的海報
- 幾組互動裝置，附型號
- 一張**裝箱單**：「左上貼海報甲；中間裝 3 號裝置，起始值設成 12；3 號裝置的玻璃罩裡，再貼海報乙」

```
 Server Component  ＝ 在廠內印好的海報        → 送結果
 Client Component  ＝ 寄到現場組裝的互動裝置  → 送程式＋起始值
 Flight            ＝ 裝箱單                  → 說明什麼東西放哪裡
```

裝置不必知道玻璃罩裡的海報怎麼印的，它只負責留一個位置。

類比失準的地方：海報內容要換，得重印整張再貼。Flight 送來新的一份時，React 會拿它和畫面上現有的比對，只改有變的部分，而且**現場的裝置不必拆下來**，正在顯示的東西還在。這一點後面會實測。

## 核心：一個唯讀排程板

沒有任何標記的檔案就是 Server Component：

```tsx
import { buildReport } from "./src/report.ts"; // v1 的報表，連同 zod，一行都沒改
import { bookingsOn, rooms } from "./db.ts";
import { Fold } from "./ui/Fold.tsx";

export function Root({ url }: { url: URL }) {
  const date = url.searchParams.get("date") ?? "2026-12-02";
  return (
    <html lang="zh-Hant-TW">
      …
        <Board date={date} />
        <Fold title="使用率報表"><Report date={date} /></Fold>
      …
  );
}

async function Report({ date }: { date: string }) {
  return <pre id="report">{buildReport(await rooms(), await bookingsOn(date))}</pre>;
}
```

`Report` 是 `async` 函式，直接 `await` 資料庫，沒有 effect、沒有讀取中的 state、沒有 API。它做得到，是因為它只執行一次，不會因為 state 改變而重跑；也因此不能用 `useState`、`useEffect`，不能寫 `onClick`。

需要互動的 `Fold` 是另一個檔案：

```tsx
"use client";
import { useState, type ReactNode } from "react";

export function Fold({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <section>
      <button id="fold" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{title}</button>
      {open && children}
    </section>
  );
}
```

> **語法速讀**：檔案開頭的 `"use client"` 是一個字串，對 JavaScript 沒有作用，打包工具看到它才會特別處理。它必須在所有 `import` 之前。

注意 `<Fold><Report /></Fold>`：瀏覽器執行的元件，裡面包著伺服器執行的元件。`Fold` 收到的 `children` 是已經算好的結果，它只決定要不要放出來。

### 逐行讀 Flight

伺服器把整棵樹算完，用一種叫 **Flight** 的格式送出：

```bash
node ch32/look.ts
```

```text
1:I["45d24d0163b0",[],"Nav",1]
3:I["a3684780daee",[],"Fold",1]
0:{"root":["$","html",null,{"lang":"zh-Hant-TW","children":[["$","head",null,{"children":[["$","meta",null,{"charSet":"utf-8"}],["$","title",null,{"children":"唯讀排程板"}]]}],["$","body",null,{"children":[["$","h1",null,{"id":"date","children":"12月2日週三"}],["$","$L1",null,{"date":"2026-12-02"}],"$L2",["$","$L3",null,{"title":"使用率報表","children":"$L4"}]]}]]}]}
5:I["c1fafd4969b4",[],"Filter",1]
2:["$","$L5",null,{"items":[{"name":"Taipei","row":["$","span",null,{"children":["Taipei","（",6," 人）：","16:30–18:00 供應商來訪"]}]},{"name":"Tokyo","row":["$","span",null,{"children":["Tokyo","（",12," 人）：","15:00–16:00 專案週報"]}]},{"name":"Seoul","row":["$","span",null,{"children":["Seoul","（",4," 人）：","整天空著"]}]}]}]
4:["$","pre",null,{"id":"report","children":"會議室使用率\nTaipei\t13%\nTokyo\t8%\nSeoul\t0%"}]
```

每一行是「編號：內容」：

- `1:I[…,"Nav",…]`：`I` 代表匯入。1 號是瀏覽器端的 `Nav`，前面那串是它在瀏覽器程式裡的代號。這就是「3 號裝置的型號」。
- `0:{"root":["$","html",…`：`"$"` 開頭的陣列是一個 React 元素，依序是型別、key、props。和 [Ch 12](./12-mini-react-elements.md) 的元素是同一個東西，寫成 JSON。
- `["$","$L1",null,{"date":"2026-12-02"}]`：型別欄不是標籤名而是 `$L1`，意思是「去用 1 號」。後面的物件是要傳給它的 props。
- `"$L2"`：這裡先留空，等 2 號送到再填。`Board` 是 async，外殼不必等它，於是它晚一點以 `2:` 開頭的那行出現。串流就這麼做，沒有另外的機制。
- `4:["$","pre",…"會議室使用率\nTaipei\t13%…`：報表只剩結果。`buildReport` 和 zod 都不在裡面。

`Root`、`Board`、`Report` 這三個名字完全沒有出現。它們在伺服器執行完就消失了，瀏覽器不知道有過這些元件。

再看一次 4 號。報表預設是收合的，畫面上沒有它，內容卻已經送來了。**伺服器不知道瀏覽器的 state**，凡是傳給 Client Component 的 `children`，不管最後顯不顯示都會送。收合的區塊如果很大，或不該給這個人看，就不能靠 `Fold` 藏。

### 什麼沒有送出去

```text
瀏覽器收到的程式裡有沒有｜RSC 版｜純瀏覽器版
報表的程式｜沒有｜有
zod｜沒有｜有
資料庫連線字串｜沒有｜沒有
搜尋框｜有｜有
JavaScript（gzip）｜76.8 kB｜90.3 kB
純瀏覽器版切出報表，首頁｜｜69.2 kB
純瀏覽器版切出報表，按下才下載｜｜22.2 kB
換到隔天要收（未壓縮）｜939 位元組｜283 位元組
```

少了 13.5 kB，看起來很好。但往下看一行：純瀏覽器版如果把報表切出去、按了才下載（[Ch 35](./35-code-splitting.md)），首頁只有 69.2 kB，**比 RSC 版小 7.6 kB**。RSC 要在瀏覽器多放一段解讀 Flight 的程式，這是固定成本。react-dom 也一樣要送，因為仍有互動的部分。

Ch 35 做同一件事，量到的首頁是 71.0 kB。壓縮方式相同，差在對象：那裡切的是完整的排程板（切之前 91.8 kB），這裡的對照組只有唯讀清單（切之前 90.3 kB）；那裡還多了載入失敗的訊息與預載。要和 RSC 比，請用畫面相同的 69.2。

最後一行也要看：換一天，JSON 是 283 位元組，Flight 是 939 位元組。Flight 帶的是「畫面長怎樣」，標籤與文字都在裡面；JSON 只帶資料，因為畫面的程式早就在瀏覽器了。

所以對這塊板子，RSC 沒有比較小。它的優勢隨著「只負責顯示的程式」變多而累積：Markdown 轉換、語法上色、大型圖示集、複雜的格式化、一整頁一整頁的內容。固定成本付一次，省下的每加一個功能多一點。採用前量自己的 app，不要引用別人的數字。

## 底層機制：兩個模組圖

打包時會產生兩份互相獨立的模組圖，一份給伺服器、一份給瀏覽器：

```
 伺服器的圖                              瀏覽器的圖
 root.tsx                                （進入點由 Flight 決定）
  ├─ src/report.ts ── zod                 ui/Fold.tsx ── react
  ├─ db.ts ── 資料                        ui/Filter.tsx
  ├─ src/format.ts                        ui/Nav.tsx ── shared/domain.ts
  └─ ui/Fold.tsx  ◀─ "use client"
       到這裡停下來，換成一張「代號」
```

伺服器的圖走到標了 `"use client"` 的檔案就停，不執行它的內容，換成一個指向瀏覽器程式的代號。那個檔案變成瀏覽器圖的一個**進入點**，它匯入的所有東西也跟著進瀏覽器。

這解釋了三件常被誤會的事：

**`"use client"` 標在門口，不用每個檔案都標。** `Fold.tsx` 匯入的檔案，不管有沒有標，都屬於瀏覽器。每個元件檔都加一次，等於到處開門，最後什麼都搬過去了。

**同一個檔案可以兩邊都有。** `shared/domain.ts` 被伺服器用，也被 `Nav` 用，於是兩份程式裡各有一份。純函式這樣沒有問題；裡面若有模組變數，兩邊是兩個不同的變數。伺服器那邊的 `react` 也是特製的版本，[Ch 5](./05-modules.md) 看過的 `react-server` 條件讓它解析到沒有 `useState` 的檔案。

**決定邊界的是匯入，不是誰包著誰。** `<Fold><Report /></Fold>` 裡，`Report` 在畫面上是 `Fold` 的孩子，但匯入 `Report` 的是 `root.tsx`，所以它在伺服器。如果改成在 `Fold.tsx` 裡 `import { Report }`，它就進瀏覽器了。

### 走錯門的後果

假設有人在 `Fold.tsx` 裡想顯示預約筆數，順手匯入了 `db.ts`：

```tsx
"use client";
import { bookingsOn } from "../db.ts"; // 看起來只是呼叫一個函式
```

```bash
node ch32/boundary.ts
```

```text
原本的寫法：打包成功，瀏覽器的程式裡沒有資料庫連線字串
Fold 直接匯入 db.ts：打包成功，瀏覽器的程式裡有資料庫連線字串
同上，db.ts 加了 server-only：打包失敗
  Build failed with 1 error:
  [plugin rsc:validate-imports] app/db.ts
  Error: 'server-only' cannot be imported in client build ('ssr' environment):
  imported by app/db.ts
只加 server-only，沒有誤用：打包成功，瀏覽器的程式裡沒有資料庫連線字串
```

第二行是真正的事故：型別檢查通過、打包成功、功能看起來正常，資料庫密碼躺在公開的 JavaScript 檔裡。真實的資料庫驅動程式在瀏覽器裡通常跑不動，會當場壞掉；讀設定檔、寫死的金鑰、內部網址這類東西則不會有任何症狀。

防線是在碰到機密的檔案第一行寫 `import "server-only"`。它沒有內容，唯一的作用是被瀏覽器端匯入時讓打包失敗。審查 RSC 專案的第一個動作：找出所有碰資料庫與金鑰的檔案，看第一行。

反方向的錯比較溫和。忘了替 `Filter.tsx` 加 `"use client"`：

```text
5 組型別檢查通過；忘了 use client 的那組：也通過，型別檢查抓不到
```

```text
Filter 忘了 use client：打包成功，瀏覽器的程式裡沒有資料庫連線字串，打開頁面時：An error occurred in the Server Components render. The specific message is omitted in production builds to avoid leaking sensitive details. A digest property is included on this error instance which may provide additional details about the nature of the error.
Filter 忘了 use client，開發版：打包成功，瀏覽器的程式裡沒有資料庫連線字串，打開頁面時：import_react_react_server.useState is not a function or its return value is not iterable
```

型別檢查和打包都放行，要打開頁面才會壞。正式版故意不說原因，免得把伺服器的細節漏給使用者。所以至少要有一個測試真的把每一頁打開一次（[Ch 37](./37-end-to-end-testing.md)）。各框架會不會提早在打包時提醒不一定，評估框架時可以拿這個例子去試。

## 什麼過得了邊界

傳給 Client Component 的 props 會變成 Flight 的文字，再還原回來。逐一試：

```bash
node ch32/props.ts
```

```text
可以｜字串｜string Tokyo
可以｜undefined｜undefined
可以｜bigint｜bigint 12
可以｜Date｜Date，2026 年
可以｜Map｜Map，1 項
可以｜Promise｜Promise，結果是 陣列，3 項
可以｜JSX｜一個元素：粗體
可以｜Server Function｜function (...args) => server(...args)
不行｜一般函式｜Functions cannot be passed directly to Client Components unless you explicitly expose it by marking it with "use server".
不行｜類別的實例｜Only plain objects, and a few built-ins, can be passed to Client Components from Server Components.
不行｜沒註冊的 Symbol｜Only global symbols received from Symbol.for(...) can be passed to Client Components.
可以｜直接用 Context（19.3）｜讀到「深色」
```

比 JSON 寬得多：`undefined`、`bigint`、`Date`、`Map` 都能原樣還原。

**Promise 可以傳**，這點很實用。伺服器開始查詢但不 `await`，把 Promise 交給 Client Component，那邊用 `use()` 讀，外面包 Suspense。頁面先出現，結果晚一點串流過來。

**一般函式不行**，這是最常遇到的錯誤。`<Fold onOpen={() => log()} />` 寫在 Server Component 裡，函式是伺服器上的一段程式，瀏覽器沒有它。三種解法：把那段邏輯搬進 Client Component；它真的該在伺服器執行，就標 `"use server"` 變成 Server Function（[下一章](./33-server-functions-security.md)）；或把「給函式畫東西」改成「直接給畫好的東西」。本章的 `Filter` 用的是第三種：

```tsx
<Filter items={rooms.map((r) => ({ name: r.name, row: <Row room={r} /> }))} />
```

瀏覽器拿到的是名稱加上畫好的列，由它決定顯示哪幾列。如果寫成 `renderRow={(r) => …}`，就過不了邊界。

表中最後一列是 19.3 新增的：從 `"use client"` 檔案匯出的 Context，可以在 Server Component 裡直接當 Provider 用。更早的版本要另外包一個 Client Component。

## 換頁時，現場的裝置不拆

RSC 換頁是向伺服器再要一份 Flight，拿來和畫面比對。在搜尋框打 `tai`、打開報表，然後按「後一天」：

```bash
node ch32/state.ts
```

```text
｜日期｜搜尋框｜清單｜報表
換日期前｜12月2日週三｜tai｜Taipei（6 人）：16:30–18:00 供應商來訪｜Taipei 13%
換日期後｜12月3日週四｜tai｜Taipei（6 人）：10:00–11:00 週會｜Taipei 8%
換日期送出的請求：POST /_.rsc
關掉 JavaScript，按後一天：12月3日週四，清單 3 列
```

伺服器產生的內容全部換新，搜尋字串和展開狀態都還在。原因是 [Ch 13](./13-mini-react-reconciliation.md) 的調和規則：Flight 解出來是元素樹，`Filter` 在同樣的位置、同樣的型別，React 就沿用原本的 fiber 和 state。如果伺服器直接送 HTML 片段來替換，這些 state 會隨著舊 DOM 一起消失。

（這個迷你框架沒有寫換頁功能，實驗借用「呼叫任何 Server Function 就重算整頁」的行為，所以看到的是 `POST`。正式框架換頁用 `GET`，可以預先抓、可以快取。）

代價在同一張表看不出來：**每一次換日期都要回伺服器**。純瀏覽器版看過的日期可以從快取拿，斷網也能翻（[Ch 26](./26-server-state-cache.md)、[Ch 40](./40-offline-pwa.md)）；這裡網路斷了就停在原地。搜尋則完全不必回去，因為列早就送到了。

最後一行是附贈的：連結是真的 `<a href>`，伺服器每個網址都能產生完整 HTML，所以沒有 JavaScript 也能翻頁。

## 和 SSR 是兩回事

兩個詞常被混用，因為多數框架同時開著。它們回答不同的問題：

| | 問題 | 產物 |
|---|---|---|
| RSC | 元件**在哪裡**執行、程式要不要送 | Flight |
| SSR | 第一次打開時，先給**什麼**看 | HTML |

本章的迷你框架依序做兩件事：先算出 Flight，再把 Flight 當輸入，渲染成 HTML（`tools/rsc/entry.ssr.tsx`）。Client Component 在第二步也會執行，和上一章一樣，所以 `"use client"` 的元件**仍然會在伺服器跑一次**，裡面照樣不能直接讀 `window`。這個標記的名字很容易讓人以為相反。

四種組合都存在：

| | 有 SSR | 沒有 SSR |
|---|---|---|
| **有 RSC** | Next.js App Router、本章 | 先給空殼，瀏覽器再要 Flight。Waku 有一個不穩定的選項可以逐頁這樣設（依官方文件，未實測） |
| **沒有 RSC** | [Ch 31](./31-ssr-hydration-streaming.md) | 一般的單頁應用，排程板 v1 |

RSC 也不一定要有執行中的伺服器。官方文件說明 Server Component 可以在建置時執行一次，產物放在靜態主機。

## 瀑布搬了家

[Ch 27](./27-routing.md) 說過，第二個查詢要用第一個的結果時，loader 也救不了瀑布。把它搬到伺服器，差別在每一趟的距離：

```
 在瀏覽器：查會議室 ──150ms──▶ 查預約 ──150ms──▶ 查預約人 ──150ms──▶ 畫   約 450 ms
 在伺服器：──150ms── [查 5ms][查 5ms][查 5ms] ──▶ 畫                      約 165 ms
```

（這是假設往返 150 毫秒、機房內 5 毫秒的估算，不是量測。）

趟數沒有減少，每一趟變短了。這也帶來新的壞習慣：元件各自 `await`，父子層層等待，在開發機上完全沒感覺，資料庫離得遠或查詢變慢時就排成一列。互相獨立的查詢仍然要一起開始，本章的 `Board` 就用了 `Promise.all`。

## 對比與取捨

各框架的支援現況，2026-12-29 查各家官方文件，全部未實測：

| 框架 | RSC 現況 |
|---|---|
| Next.js App Router | 穩定，而且是預設 |
| React Router | 文件標明實驗性，小版本也可能有不相容的改動 |
| TanStack Start | 文件標明實驗性 |
| Parcel | 內建支援，標為 beta |
| Waku | 以 RSC 為核心；npm 上是 1.0.0-rc.8 |
| @vitejs/plugin-rsc | 0.5.x，給框架作者用的底層 |

React 官方的說法要分開讀：Server Components 這個功能在 19 穩定，小版本之間不會壞；但給框架用的**底層 API 不守語意化版本**。自己拿 plugin-rsc 拼一個框架，等於每次升級 React 都要重新驗證。正式產品選有人維護的框架。

什麼時候值得：

| 情況 | 建議 |
|---|---|
| 內容多、互動少，畫面用到很重的格式化套件 | 適合 |
| 已經在用 Next.js App Router | 它就是預設，學會邊界比較重要 |
| 後端是別的語言，前端只有靜態主機 | 要多養一層 Node 伺服器，先算這筆帳 |
| 長時間開著、反覆操作同一批資料，例如排程板 | 收益小；每次操作都要回伺服器 |
| 要離線使用 | 不適合 |

排程板維持純瀏覽器的做法。它的報表用程式切割就能解決，不值得為了 13.5 kB 換整個架構。

## 踩雷集錦

1. **以為沒標 `"use client"` 的就是 Server Component**：看是誰匯入它。被瀏覽器端的檔案匯入，它就在瀏覽器執行。
2. **以為 Server Component 用 `"use server"` 標記**：`"use server"` 標的是「可以從瀏覽器呼叫的函式」，等於開一個公開端點。把它加在讀資料的檔案上，就把那些函式全部公開了，見下一章。
3. **把 `"use client"` 放在最上層的版面元件**：從那裡往下匯入的都進瀏覽器，RSC 等於沒用。往葉子推，需要包住內容時用 `children`。
4. **整個物件丟給 Client Component**：`<Card user={user} />` 會把 user 的每個欄位寫進 Flight，任何人看得到。只傳要用的欄位。
5. **在 Server Component 裡讀 `Date.now()` 或亂數，然後期待它會更新**：它只在這次請求執行一次，除非再要一份 Flight。
6. **正式版只看到「message is omitted」就去猜**：錯誤附有 `digest`，伺服器記錄裡有同一個代號的完整訊息。前提是伺服器有把它記下來。

## 進階：再往深一層

### 為什麼不直接送 HTML

第一次打開時送的就是 HTML。之後的更新如果也送 HTML，瀏覽器只能把舊的拆掉換新的，焦點、輸入、展開狀態、動畫都會中斷，htmx 這類工具因此提供了各種「怎麼換」的選項。送元素樹，就能重用 React 既有的調和，並且能在任意深度插入 Client Component、傳結構化的 props、晚到的部分用編號補上。

代價是 Flight 得由 React 解讀，格式也沒有對外承諾穩定。它是 React 伺服器與 React 用戶端之間的內部語言，不要自己寫程式解析它來做功能。拿來除錯和檢查外洩則很合適，下一章會寫一支掃描器。

### 開發版的 Flight 不能拿來判斷外洩

開發版會多送元件名稱、props、檔案路徑等除錯資訊，連只在伺服器用到的值也可能出現在裡面。所以檢查「有沒有多送」一定要用正式版的輸出。反過來說，不要把開發伺服器開放給外面的人連。

### 給資深工程師的審查順序

1. 列出所有 `"use client"` 檔案，看它們的匯入清單。有沒有重的套件，有沒有碰到設定或金鑰的檔案？
2. 列出傳給 Client Component 的 props，找整包傳的物件。
3. 找出碰機密的檔案，確認第一行是 `import "server-only"`。
4. 找父子兩層都 `await` 的地方，問能不能一起開始。
5. 打包後量一次瀏覽器收到的大小，和拆分過的純瀏覽器版比較。

## 動手練習

1. **先預測**：在 `root.tsx` 的 `Report` 外面拿掉 `<Fold>`，改成直接顯示。Flight 會少掉什麼、多出什麼？瀏覽器的 JavaScript 會變小嗎？

   <details>
   <summary>參考解答</summary>

   `…"Fold"…` 那行消失，原本放 `Fold` 的位置換成報表本身的參考，編號跟著重排。報表那行內容不變，因為它本來就有送。JavaScript 只小了一點點（實測 0.1 kB），少的是 `Fold`；react-dom 和 Flight 用戶端都還在。想要大幅變小，得把整頁的互動都拿掉，那時該考慮的是根本不送 React。

   </details>

2. **把日期格式化搬家**。`Nav` 想顯示「後一天（12月3日週四）」。直接在 `Nav.tsx` 匯入 `src/format.ts` 會怎樣？有沒有不必匯入的做法？

   <details>
   <summary>參考解答</summary>

   匯入可以動，`format.ts` 會同時存在兩邊。v1 的版本沒有指定時區（FE-12），於是伺服器產生的 HTML 和瀏覽器算出來的可能不同，變成上一章的水合不一致。

   不必匯入的做法：在 `root.tsx` 算好字串，用 `label` 傳給 `Nav`。結果只算一次、只在伺服器算，沒有不一致的機會，也少送一份程式。能傳結果就不要傳做法。

   </details>

3. **審查**。同事把會議室頁改成這樣，說「加上 `use client` 就能用了」。指出至少三個問題：

   ```tsx
   "use client";
   import { db } from "../db.ts";
   import { marked } from "marked";

   export default async function RoomPage({ id }) {
     const room = await db.room(id);
     const [liked, setLiked] = useState(false);
     return <article>
       <div dangerouslySetInnerHTML={{ __html: marked(room.note) }} />
       <button onClick={() => setLiked(!liked)}>收藏</button>
     </article>;
   }
   ```

   <details>
   <summary>參考解答</summary>

   - 資料庫存取跟著進瀏覽器，可能帶著連線資訊。
   - `marked` 整包送到瀏覽器，只為了轉換一段不會變的文字。
   - Client Component 不能是 async 函式：每次渲染都會產生新的 Promise。
   - 備註是使用者填的，轉成 HTML 後直接塞進去是 XSS（[Ch 41](./41-frontend-security.md)）。

   改法：頁面拿掉 `"use client"`，保留 `await` 與 `marked`（輸出要消毒），把收藏按鈕獨立成 `LikeButton.tsx`，只有它標 `"use client"`，只收 `roomId`。

   </details>

## 本章重點整理

- Server Component 只在伺服器執行，送出的是結果；Flight 是「元素樹＋瀏覽器元件的代號與 props」。
- `"use client"` 是瀏覽器模組圖的進入點。決定元件在哪邊的是匯入關係，不是畫面上的包含關係。
- 傳給 Client Component 的一切都會送出去，包括收合起來沒顯示的內容。
- RSC 有固定成本。這塊小板子用 RSC 反而比做好程式切割的版本多 7.6 kB，要量了才知道。
- RSC 管程式在哪裡執行，SSR 管第一眼看到什麼，兩者可以各自開關。

## 自我檢核

- [ ] 拿到一段 Flight，能指出哪些是元素、哪些是瀏覽器元件、哪些是晚到的內容
- [ ] 能解釋為什麼 `<Fold><Report /></Fold>` 的 `Report` 可以留在伺服器
- [ ] 看到「函式不能傳給 Client Component」的錯誤，能說出三種解法
- [ ] 能說明 `"use client"` 的元件為什麼仍會在伺服器執行一次
- [ ] 能舉出一個不該用 RSC 的產品，並說出量測的依據

## 延伸閱讀

- **['use client'](https://react.dev/reference/rsc/use-client)** — React 官方文件
  - **讀哪裡**：「How `'use client'` marks client code」整節與「Serializable types」清單
  - **學到什麼**：模組相依樹和渲染樹的差別，附圖；本章的邊界規則就在這裡
  - **前提知識**：讀完本章
- **[Server Components](https://react.dev/reference/rsc/server-components)** — React 官方文件
  - **讀哪裡**：從「Server Components without a Server」讀到「Async components with Server Components」；開頭的 Note 說明哪些 API 不守語意化版本
  - **學到什麼**：建置時執行與請求時執行兩種用法
  - **前提知識**：無
- **[Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)** — Next.js 官方文件（2026-11-25 更新）
  - **讀哪裡**：「How do Server and Client Components work in Next.js?」與「Preventing environment poisoning」
  - **學到什麼**：正式框架怎麼組合本章的零件，以及 `server-only` 的用法
  - **前提知識**：本章的兩個模組圖
- **[React Server Components](https://reactrouter.com/how-to/react-server-components)** — React Router 官方文件
  - **讀哪裡**：開頭的警告與「Server Component Routes」
  - **學到什麼**：同一套機制在另一個框架長什麼樣子，以及「實驗性」實際代表什麼
  - **前提知識**：[Ch 27](./27-routing.md)

瀏覽器現在可以直接呼叫伺服器上的函式，寫起來和呼叫本地函式一樣。這份方便也藏起了一件事：那是一個公開的 HTTP 端點。

→ [Ch 33 — Server Functions 與安全邊界](./33-server-functions-security.md)
