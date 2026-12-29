# Ch 27 — 路由：網址也是狀態

> **目標**：能決定哪些 state 該進網址；看懂一個前端路由替你做了哪些事、漏了哪些事；並能用 loader 拿掉巢狀畫面的請求瀑布。

> **環境**：`lab/ch27/`、React 19.3.1、react-router 8.5.5、Chromium 161。次數與通過項目可以重現。React Router 的 framework 模式沒有安裝，提到時依據官方文件，未實測。

## 為什麼需要這個？

怡君翻到 12 月 3 日，想請 Kevin 確認那天的時段，於是把網址貼過去。Kevin 打開，看到的是 12 月 2 日。

```bash
node tools/repro.ts FE-07
```

```text
FE-07 重現  重新整理就回到今天，網址不能分享
      網址 /，重整後 2026-12-02
```

日期放在 `useState` 裡，只有怡君的這個分頁知道。重新整理會消失，上一頁會離開整個排程板，加書籤存到的永遠是今天。

傳統的多頁網站沒有這個問題，因為每換一次畫面就換一次網址，不想要都不行。單頁應用自己換畫面，網址要不要跟上，變成要寫程式才會發生的事。[Ch 16](./16-where-state-lives.md) 判斷過日期該放進網址，這一章把它做出來，再看整個 app 有好幾頁時怎麼辦。

## 先建立直覺

在圖書館請人幫忙拿一本書，有兩種說法：

- 「從大門進去，右轉，經過影印機，第二排往裡面走。」
- 「索書號 496.1 / 4433。」

第一種是**路徑的歷史**，得從同一個門口開始走才有用。第二種是**位置**，任何人、任何時候，從哪裡出發都找得到。

```
沒有網址：打開 app ─▶ 按後一天 ─▶ 按後一天 ─▶ 點 Tokyo       （要重走一遍）
有網址：  /rooms/tokyo?date=2026-12-04 ─────────────▶ 同一個畫面
```

好的網址是索書號：光看它，就能把畫面重新做出來。

類比失準的地方：同一個索書號，每個人拿到同一本書。同一個網址，每個人看到的卻可能不同，因為權限不同、資料也一直在變。網址記的是「看哪裡」，不記「當時看到什麼」。

## 核心：網址 → 資料 → 畫面

路由（router）做的事是一條單向的線：

```
        match            load             render
網址 ──────────▶ 哪一頁 ──────────▶ 資料 ──────────▶ 畫面
  ▲               ＋參數                               │
  └──────────────── 點連結、上一頁 ◀──────────────────┘
```

使用者的操作不直接改畫面，它改網址，畫面跟著網址走。只要這條線沒有岔路，重新整理、分享、上一頁都會自動正確，因為三者都只是「給你一個網址，請做出畫面」。

### 先改一個 state：排程板的日期

排程板只有一頁，不必引進整套路由，換掉 `useDate.ts` 就夠了。介面不變，其他檔案都不用動：

```ts
export function useDate(): [string, (d: string) => void] {
  const [date, setDate] = useState(() => dateFrom(location.search));
  useEffect(() => { // 上一頁、下一頁：網址先變，畫面跟上
    const moved = () => setDate(dateFrom(location.search));
    addEventListener("popstate", moved);
    return () => removeEventListener("popstate", moved);
  }, []);
  useEffect(() => { // 分頁標籤、書籤和歷史清單都靠它分辨
    document.title = `${formatDate(date)} · 排程板`;
  }, [date]);
  const go = useCallback((d: string) => {
    const url = new URL(location.href); // 從現在的網址改起，其他參數才不會掉
    if (url.searchParams.get("date") === d) return;
    url.searchParams.set("date", d);
    history.pushState(null, "", url);
    setDate(d);
  }, []);
  return [date, go];
}
```

> **語法速讀**：`history.pushState(state, "", url)` 在歷史清單加一筆並改掉網址列，**不會**載入那個網址。第二個參數是歷史遺留，固定傳空字串。使用者按上一頁或下一頁時，瀏覽器觸發 `popstate` 事件；自己呼叫 `pushState` 不會觸發，所以下一行要自己更新畫面。

`go` 包了 `useCallback`，因為它會放進 context，換一個新函式會讓讀 context 的元件都重跑（[Ch 18](./18-context-external-store.md)）。

```bash
node ch27/date.ts
```

```text
按兩次後一天：網址 /?date=2026-12-04，標題「12月4日週五 · 排程板」
把網址貼到另一個分頁：2026-12-04
按上一頁：2026-12-03，格子「週會、客戶簡報（Kevin）」，連線 1 條
```

```bash
node tools/repro.ts FE-07 --overlay ch27/app --expect-fixed
```

```text
FE-07 沒有重現  重新整理就回到今天，網址不能分享
      網址 /?date=2026-12-03，重整後 2026-12-03
0/1 條重現
```

伺服器也要配合。直接打開 `/rooms/tokyo` 時，瀏覽器真的會向伺服器要這個路徑，伺服器得回同一份 `index.html`。本課的假後端已經這樣做。部署到靜態主機時，這條規則常被漏掉，症狀是「點進去正常，重新整理就 404」。

### 網址是外部輸入

任何人都能改網址，舊郵件裡的連結、被聊天軟體截斷的連結也都會進來。所以讀出來的值要檢查，和檢查後端回應是同一件事（[Ch 10](./10-runtime-validation.md)）。常見的檢查是「符合 `YYYY-MM-DD`，而且 `Date.parse` 不是 `NaN`」。拿八個網址去試，左邊是這種寫法，右邊是本章的：

```text
（沒有參數） → 2026-12-02；2026-12-02
?date= → 2026-12-02；2026-12-02
?date=2027-02-30 → 2027-02-30；2026-12-02
?date=2027-13-01 → 2026-12-02；2026-12-02
?date=明天 → 2026-12-02；2026-12-02
?date=2027-1-5 → 2026-12-02；2026-12-02
?date=2026-12-03&date=2026-12-04 → 2026-12-03；2026-12-03
?date=2026-12-03 → 2026-12-03；2026-12-03
```

第三行不一樣。2 月沒有 30 日，但在 Chromium 與 Node 用的 V8 引擎裡，`Date.parse("2027-02-30")` 會往後推成 3 月 2 日，不是 `NaN`。接下來的事更糟：

```text
只檢查格式，2 月 30 日的標題是「3月2日週二」
  還訂得到：後端存下 2027-02-30「面談」
```

標題寫 3 月 2 日，使用者照著訂，預約卻存在一個不存在的日子。真的翻到 3 月 2 日時看不到它，也沒有人會跟它衝突。後端的規則用了同一種檢查，一起漏掉。

修法是**轉回去比對**：把毫秒數轉回字串，和原本的一樣才算數。

```ts
export function dateFrom(search: string): string {
  const d = new URLSearchParams(search).get("date") ?? "";
  const ms = /^\d{4}-\d{2}-\d{2}$/.test(d) ? Date.parse(d) : NaN;
  return !Number.isNaN(ms) && new Date(ms).toISOString().slice(0, 10) === d ? d : TODAY;
}
```

（`answers/fixed` 的 `useDate.ts` 用的就是只檢查格式的寫法，那是一份參考修正，不是滿分答案。）

壞值要怎麼處理是產品決定。日期退回今天，使用者一眼看得出來。如果是訂單編號，就該明說找不到，不要默默換成別的東西。

## 哪些 state 該進網址

判斷句：**把這個網址傳給同事，對方該看到同樣的這一塊嗎？** 重新整理後，自己會期待它還在嗎？

| state | 進網址？ | 理由 |
|---|---|---|
| 日期、會議室、頁碼、排序 | 進，新增一筆歷史 | 「在看哪裡」。上一頁應該回到前一個位置 |
| 搜尋字串 | 看情況；要進就**取代**目前這筆 | 每個字都新增一筆，要按五次上一頁才退得出去 |
| 打開的對話框 | 內容值得分享才進 | 手機使用者習慣用上一頁關掉它 |
| 選取的格子、焦點 | 不進 | 只對這一次操作有意義 |
| 表單草稿 | 不進 | 網址會留在歷史、伺服器紀錄與別人的聊天視窗 |
| 權杖、個人資料 | 絕對不進 | 同上，而且會被當成附件轉寄 |

「取代」是 `history.replaceState`，參數和 `pushState` 相同，只改目前這一筆。排程板這一版只放日期；搜尋是翻找時的暫時動作，留在元件。

## 底層機制：自己寫一個路由

頁面多起來就需要分派。`ch27/mini` 有三頁：某一天的會議室清單 `/`、單一會議室 `/rooms/:room`、找不到。比對網址只要十行：

```ts
/** match("/rooms/:room", "/rooms/tokyo") → { room: "tokyo" }；對不上是 null。 */
export function match(pattern: string, path: string): Record<string, string> | null {
  const want = pattern.split("/"), got = path.split("/"), params: Record<string, string> = {};
  if (want.length !== got.length) return null;
  for (const [i, part] of want.entries()) {
    if (part.startsWith(":")) params[part.slice(1)] = decodeURIComponent(got[i]!); // 長度相同，一定有
    else if (part !== got[i]) return null;
  }
  return params;
}
```

讓 `room` 這個名字出現在型別裡的寫法，在 [Ch 9](./09-conditional-mapped-types.md)。

困難不在比對，在**接管瀏覽器原本做的事**。整頁載入時，瀏覽器會換標題、把捲動歸零、把焦點放回開頭、取消上一頁沒做完的請求。你攔下連結，這些就全部變成你的工作。

同樣三頁，寫四個版本，跑同一套十二項檢查。檢查只用滑鼠、鍵盤和上一頁操作，不看內部：

```bash
node ch27/check.ts
```

```text
最先想到的：7/12，JavaScript 69.0 kB（gzip）
  沒過：上一頁、下一頁，畫面跟著網址
  沒過：按住 Ctrl 或 ⌘ 點連結，開新分頁
  沒過：前進到頂端，上一頁回到原來的位置
  沒過：有沒送出的內容，按連結和上一頁都先問
  沒過：連按兩個連結，慢的不會蓋掉後按的
History API：10/12，JavaScript 69.5 kB（gzip）
  沒過：前進到頂端，上一頁回到原來的位置
  沒過：有沒送出的內容，按連結和上一頁都先問
Navigation API：12/12，JavaScript 69.5 kB（gzip）
React Router：12/12，JavaScript 100.7 kB（gzip）
```

其餘七項是：直接打開內頁、重新整理、不重新載入整頁、亂寫的網址、分頁標題、換頁後的焦點、讀取失敗。標題和焦點寫在共用的 `pages.tsx`，所以四版都過。

### 第一版：改網址、設 state

```tsx
<a href={to} onClick={(e) => { e.preventDefault(); go(to); }}>{children}</a>
```

這是最容易想到的第一版。平常點來點去都正常，五項沒過的都是「稍微離開主線」的操作。`preventDefault` 連按住 ⌘ 的點擊一起擋掉，使用者想開新分頁，畫面卻在原地換掉了。

### 第二版：History API，49 行

`ch27/mini/src/router.ts` 在整頁監聽一次點擊，先判斷該不該接手：

```ts
/** 這次點擊該不該由我們接手？修飾鍵、下載、別的網站，都交還給瀏覽器。 */
function ours(e: MouseEvent): HTMLAnchorElement | null {
  const a = e.target instanceof Element ? e.target.closest("a") : null;
  if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return null;
  return a.origin === location.origin && !a.target && !a.hasAttribute("download") ? a : null;
}
```

因此頁面裡寫的是普通的 `<a href>`。**會換網址的東西用連結，會改資料的東西用按鈕**：連結可以開新分頁、複製網址、被報讀軟體列進連結清單，`<div onClick={() => navigate(…)}>` 一樣都沒有。

其餘的部分是：`popstate` 時重讀網址、每次換頁用 `AbortController` 取消上一次、換頁後捲到頂端。

剩下兩項沒過，都不是多寫幾行就能漂亮解決的：

- **捲動位置**。按上一頁時，瀏覽器會自動還原捲動位置，但那一刻清單的資料還沒回來。頁面只有一個視窗高，沒有 900 像素可以捲，還原的結果是 0。等資料到了，瀏覽器已經做完它的事。
- **攔住上一頁**。`popstate` 發生時網址已經換好了，沒有東西可以取消。只能再 `history.go(1)` 退回去，還要忽略這次退回引發的 `popstate`。

### 第三版：Navigation API，29 行

[Navigation API](https://developer.mozilla.org/en-US/docs/Web/API/Navigation_API) 是為單頁應用重新設計的介面，2026 年 1 月起主要瀏覽器都支援。連結、上一頁、程式呼叫，全部經過同一個 `navigate` 事件：

```ts
navigation.addEventListener("navigate", (e) => {
  if (!e.canIntercept || e.hashChange || e.downloadRequest !== null || e.formData) return; // 照瀏覽器原本的做法
  if (unsaved.dirty && e.cancelable && !confirm("還有沒送出的內容，要離開嗎？")) return e.preventDefault();
  const url = new URL(e.destination.url), stay = url.pathname === location.pathname;
  unsaved.dirty = false;
  e.intercept({
    handler: () => show(url, e.signal), // 又換頁時，e.signal 會自動取消
    focusReset: "manual", // 焦點由 Page 元件帶到大標題
    scroll: stay ? "manual" : "after-transition", // 前進捲到頂端，上一頁還原位置
  });
});
```

兩個缺口都補上了，而且行數變少。**捲動**會等 `handler` 回傳的 Promise 完成才處理，那時資料已經在畫面上。**離開**發生在換網址之前，所以攔得住。修飾鍵不必自己判斷，開新分頁的點擊根本不會在這一頁觸發事件。

兩個限制要知道。第一次載入不會觸發 `navigate`，要自己呼叫一次。另外，2026-12-29 查證時，MDN 的總覽頁仍寫著「取消上一頁、下一頁尚未實作」，但在 Chromium 161 實測攔得住。Firefox 與 Safari 本課沒有測，正式使用前要自己確認。

### 換頁之後，焦點去哪裡

點完連結，那個 `<a>` 隨舊畫面消失，焦點掉回 `<body>`。看得見的人知道換頁了；用報讀軟體的人什麼都沒聽到。

共用的 `Page` 元件在路徑改變時，把焦點移到 `<h1 tabIndex={-1}>`。只換日期時路徑沒變，焦點留在「後一天」上，連按才不會中斷。Marcy Sutton 在 2019 年帶過五場身心障礙使用者測試，結論之一是：對報讀軟體的使用者，移到標題的效果最好；重設到整頁開頭則負擔太大。同一份研究也提到放大鏡使用者不喜歡寬大的焦點目標，另外建議提供跳過連結，所以標題不是唯一答案。樣本小，可以當起點，不能當定論。

**React Router 不替你處理焦點**，它的無障礙文件明白寫著這要自己考慮。換頁後焦點的檢查能過，是因為 `Page` 做了。

## React Router：data 模式

[React Router 8](https://reactrouter.com/start/modes) 有三種模式：declarative 只管比對與連結；**data** 加上讀取資料、送出與等待狀態；framework 再加上 Vite 外掛、型別產生與伺服器渲染。[Ch 45](./45-choosing-a-framework.md) 替排程板選的是 data 模式。

路由表寫在 React 外面，是一棵樹：

```tsx
const router = createBrowserRouter([
  {
    id: "root", path: "/", loader: rooms, Component: Shell, ErrorBoundary: Failed, HydrateFallback: () => <p>讀取中…</p>,
    children: [
      { index: true, loader: day, Component: Day, ErrorBoundary: Failed },
      { path: "rooms/:room", loader: day, action: book, Component: OneRoom, ErrorBoundary: Failed },
      { path: "*", Component: Lost },
    ],
  },
]);
```

- **巢狀**：`Shell` 是外框，子路由畫在它的 `<Outlet />` 裡。在子頁之間切換，外框不會重建。
- **`loader`**：畫面出現**之前**執行，收到 `request`，裡面有網址和一個 `signal`。又換頁時 `signal` 會取消，競態那一項就是這樣過的。
- **`action`**：`<Form method="post">` 送到這裡。完成後，頁面上的 loader 會自動重跑一次：

  ```text
  POST /api/bookings、GET /api/rooms、GET /api/bookings?date=2026-12-03
  ```

  不必記得呼叫 `reload()`。代價是連不會變的會議室清單也重抓了，要省可以用 `shouldRevalidate`。
- **`ErrorBoundary`**：loader、action 或元件丟出例外時，由最近的一層顯示，外框還在。[Ch 29](./29-error-boundaries.md) 細講錯誤邊界。
- **`useBlocker`**、**`<ScrollRestoration />`**：就是前面兩個難題的解答。

它比自寫版多約 31 kB（gzip），換來的是這些邊界情況有人維護。

### 資料還沒到，畫面要停在哪裡

同樣按「後一天」，資料要等 500 毫秒，在 200 毫秒時看一眼：

```text
最先想到的：網址 ?date=2026-12-03，畫面 12月2日週三
History API：網址 ?date=2026-12-03，畫面 12月2日週三
Navigation API：網址 ?date=2026-12-03，畫面 12月2日週三
React Router：網址 沒變，畫面 12月2日週三，提示「讀取中…」
```

自寫的三版先換網址，畫面晚半秒；這段時間複製網址會拿到新的那一天。React Router 等 loader 完成才一起換，畫面和網址始終一致，但**看起來像沒反應**。所以一定要用 `useNavigation().state` 顯示等待中，否則使用者會再按一次。整頁載入時瀏覽器有轉圈圈，單頁應用要自己畫。

## 瀑布：巢狀畫面的隱藏成本

三層巢狀的畫面，每層要一份資料。每個請求 200 毫秒，比較「元件出現後自己抓」和「loader 抓」：

```bash
node ch27/extra.ts
```

```text
元件各自抓：3 個請求分 3 波（rooms 第 0 波後、bookings?date=2026-12-02 第 1 波後、bookings?owner=yijun 第 2 波後）
路由的 loader：3 個請求分 1 波（rooms 第 0 波後、bookings?date=2026-12-02 第 0 波後、bookings?owner=yijun 第 0 波後）
```

```
元件各自抓                         loader
rooms    ████                      rooms    ████
day          ████                  day      ████
mine             ████              mine     ████
         0  200  400  600 ms                0  200 ms
```

三份資料彼此沒有關係，卻排成一列。原因在程式的形狀：`if (!data) return <p>讀取中…</p>`，子元件要等父元件拿到資料才會被畫出來，它的 effect 才會執行。每一層單獨看都合理，疊起來就慢三倍。這叫 **fetch-on-render**。

路由看到網址，就已經知道會用到哪三層，可以同時開始抓。先開始抓、再開始畫，叫 **render-as-you-fetch**。這是「把資料需求寫在路由表」真正換到的東西。

它也有做不到的事：如果第二份的網址要用第一份的內容才組得出來，瀑布就是真的，loader 也救不了。那要請後端一次給齊，或在伺服器上連續抓（[Ch 32](./32-server-components.md)）。

審查時看到元件裡有「沒資料就提早 return」，而它底下還有會抓資料的元件，就找到了一段瀑布。

## 對比與取捨

| 做法 | 適合 | 不適合 |
|---|---|---|
| 只把一兩個 state 放進網址 | 只有一頁的工具，例如現在的排程板 | 頁面會變多 |
| 自寫，History API | 想懂原理 | 正式產品：捲動與攔截都要補 |
| 自寫，Navigation API | 頁面少、使用者的瀏覽器夠新、在意大小 | 要支援較舊的瀏覽器；需要巢狀資料 |
| React Router data 模式 | 多頁、靜態部署、資料來自 API | 首次載入要先有 HTML |
| 有伺服器渲染的框架 | 首屏內容重要、需要被搜尋引擎收錄 | 不想維運伺服器 |
| 不用前端路由，整頁換 | 頁面之間沒有要保留的 state | 換頁要保留播放、草稿、連線 |

最後一列別跳過。多頁網站免費得到這一章的全部功能。

## 踩雷集錦

1. **換網址時整串重寫**：`pushState(null, "", "?date=" + d)` 會把其他參數與 `#` 後面的片段一起丟掉。從 `new URL(location.href)` 改起。
2. **網址和 state 各存一份，用 effect 互相同步**：兩個 effect 會來回觸發，上一頁被剛還原的 state 又推回去。只在「使用者操作」與「`popstate`」這兩個入口更新，畫面只讀一份。
3. **到處呼叫 `navigate()`**：在按鈕的處理函式裡換頁，使用者就失去開新分頁與複製連結。只有「做完某件事之後」才用程式換頁，例如儲存成功。
4. **在 `popstate` 裡問「確定離開嗎」**：問的時候網址已經換了，按取消也回不去。用 Navigation API 或路由函式庫的攔截功能。
5. **以為攔住了連結就攔住了離開**：關閉分頁、重新整理要另外用 `beforeunload`，它只能顯示瀏覽器制式的文字，而且使用者沒有和頁面互動過就不會出現。真正重要的內容應該存草稿。
6. **`?next=/somewhere` 直接拿來跳轉**：網址是外部輸入，對方可以填別的網站，登入頁就成了釣魚的跳板。只接受自己網站的路徑（[Ch 41](./41-frontend-security.md)）。

## 進階：再往深一層

### 為什麼 `useDate` 不直接訂閱網址

「網址才是真正的來源，state 是副本」，照 [Ch 18](./18-context-external-store.md) 的說法，應該用 `useSyncExternalStore` 直接訂閱網址。這樣寫也能通過 FE-07。差別出現在搭配 Transition 時。兩個版本都用 `startTransition` 包住換日期，資料用 Suspense 讀取，在途中看畫面：

```text
訂閱網址（useSyncExternalStore）：讀取途中，畫面上是「讀取中…」
存在 state（useState）：讀取途中，畫面上是「專案週報、供應商來訪」
```

Transition 的承諾是「新的還沒準備好，就先留著舊的」。`useSyncExternalStore` 的更新一定同步，不能標成 Transition，於是舊畫面被讀取中蓋掉。React 文件因此[不建議](https://react.dev/reference/react/useSyncExternalStore#caveats)拿外部 store 的值去決定要不要等待資料。

所以 `useDate` 存一份副本，並且只留兩個寫入點，讓兩者不會分岔。Transition 與 Suspense 本身留給 [Ch 28](./28-suspense-concurrency.md)。「不要存副本」是好規則，這裡用一份受控的副本換到能中斷的更新，理由寫得出來就可以破例。

### 路由在什麼時候載入程式碼

React Router 的 `lazy` 可以讓元件用到才下載，並且和 loader 分開，兩者平行。把 loader 也放進同一個延後載入的檔案，就多了一波：先下載程式，才知道要抓什麼。怎麼切在 [Ch 35](./35-code-splitting.md)。

### 網址是公開的介面

書籤、郵件、別的系統裡的連結，都是你看不到的呼叫者。改參數名稱等於改 API：舊的要繼續認得，或轉到新的。替網址寫幾條測試，比替元件內部寫測試更值得，因為它是真的有人依賴的承諾。

## 動手練習

1. **把搜尋字串也放進網址**。要求：分享得出去；打五個字之後，按一次上一頁就離開搜尋前的那個畫面。說明你在哪裡用 `pushState`、哪裡用 `replaceState`。

   <details>
   <summary>參考解答</summary>

   輸入時一律 `replaceState`，五個字都改同一筆。副作用是：清空搜尋不會是單獨一筆，上一頁會直接回到換日期之前。多數人要的就是這樣。

   如果產品希望「搜尋結果」算一個位置，就在第一個字 `push`，之後 `replace`，並在停止輸入或按 Enter 時才視為新的一筆。輸入框本身仍由 `useState` 控制，網址只是跟著寫。讓輸入框直接讀網址，注音組字到一半就會被寫回去，而且瀏覽器會限制短時間內改網址的次數。

   </details>

2. **找出第二版還會錯的情境**。`ch27/mini` 的 `History API` 版，在頁面裡放一個 `<a href="#rooms">跳到清單</a>`，點下去會怎樣？

   <details>
   <summary>參考解答</summary>

   `ours()` 沒有排除「只有 `#` 不同」的連結，於是被當成換頁：重抓一次資料，然後 `scrollTo(0, 0)`，捲到頂端而不是清單。Navigation API 版有 `e.hashChange`，所以沒事。補法是比較去掉 `hash` 之後的網址，相同就不接手。

   這類情境沒有盡頭：`target="_top"`、`mailto:`、SVG 裡的連結、表單的 GET 送出。這就是該用函式庫的理由。

   </details>

3. **審查**。同事的 PR 替每個會議室頁加上這段，指出兩個問題：

   ```tsx
   const { room } = useParams();
   const [tab, setTab] = useState("today");
   useEffect(() => { fetch(`/api/bookings?room=${room}`).then((r) => r.json()).then(setRows); }, [room]);
   return <div onClick={() => navigate(`/rooms/${next}`)}>下一間</div>;
   ```

   <details>
   <summary>參考解答</summary>

   - 「下一間」是 `<div>`，鍵盤到不了、不能開新分頁。改成 `<Link to>`。
   - 資料在 effect 裡抓，沒有取消，連按兩次會有競態；而且要等元件出現才開始抓。移到 loader，兩個問題一起消失。

   另外可以問：`tab` 該不該進網址？切到「本週」再重新整理，使用者會期待停在哪裡？還有一個隱藏的行為：從 Tokyo 換到 Seoul 是同一個元件，`tab` 會留著。想要重設，就給 `key={room}`（[Ch 13](./13-mini-react-reconciliation.md)）。

   </details>

## 本章重點整理

- 路由是「網址 → 資料 → 畫面」的單向線。操作改網址，畫面跟著網址走，重新整理、分享、上一頁就自動正確。
- 「在看哪裡」進網址，暫時的操作與敏感內容不進；網址是外部輸入，讀出來要驗證。
- 攔下連結就接下瀏覽器原本的工作：修飾鍵、標題、焦點、捲動、取消、離開前的詢問。
- 資料需求寫在路由表，請求才能在畫面出現之前一起出發；巢狀元件各自抓會排成瀑布。
- 連結用 `<a>`，動作用 `<button>`。

## 自我檢核

- [ ] 能說出 `pushState`、`replaceState`、`popstate` 各在什麼時候出現
- [ ] 拿到一個 state，能判斷它該不該進網址、要新增還是取代一筆歷史
- [ ] 能解釋按上一頁時，捲動位置為什麼常常還原失敗
- [ ] 能從元件程式碼看出請求瀑布，並說出什麼情況下 loader 也救不了
- [ ] 能列出換頁後至少三件要自己處理的無障礙或體驗細節

## 延伸閱讀

- **[Navigation API](https://developer.mozilla.org/en-US/docs/Web/API/Navigation_API)** — MDN
  - **讀哪裡**：「Concepts and usage」到「Limitations」
  - **學到什麼**：它和 History API 的差別，以及目前還做不到的事
  - **前提知識**：看過本章第二、三版的程式
- **[Picking a Mode](https://reactrouter.com/start/modes)** — React Router 官方文件
  - **讀哪裡**：「Decision Advice」；文末的表格查某個 API 在哪種模式可用
  - **學到什麼**：三種模式各要你自己負責什麼
  - **前提知識**：無
- **[What we learned from user testing of accessible client-side routing techniques](https://www.gatsbyjs.com/blog/2019-07-11-user-testing-accessible-client-routing/)** — Marcy Sutton（2019）
  - **讀哪裡**：各種使用者的發現，以及最後的建議
  - **學到什麼**：同一種焦點處理，對報讀軟體、放大鏡與語音操作的人感受不同
  - **前提知識**：[Ch 22](./22-accessible-widgets.md)
- **[useSyncExternalStore](https://react.dev/reference/react/useSyncExternalStore#caveats)** — React 官方文件
  - **讀哪裡**：「Caveats」最後兩條
  - **學到什麼**：外部 store 和 Transition、Suspense 合不來的原因
  - **前提知識**：[Ch 18](./18-context-external-store.md)

網址換了，舊畫面還在，新資料還在路上。這段空窗要留著舊的，還是換成「讀取中」？React 有一套專門的機制處理它。

→ [Ch 28 — Suspense 與並行功能](./28-suspense-concurrency.md)
