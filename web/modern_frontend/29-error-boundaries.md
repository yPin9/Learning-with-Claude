# Ch 29 — 錯誤邊界與局部失敗

> **目標**：能分辨哪些失敗該用回傳值、哪些該交給錯誤邊界；能替一個畫面決定邊界切在哪裡；並知道哪些錯誤邊界根本接不到。

> **環境**：`lab/ch29/`、React 與 react-dom 19.3.1 正式版、Chromium 161。輸出都可以重現。

## 為什麼需要這個？

舊系統匯入時留下一筆壞資料，`start` 是 `null`。怡君翻到 12 月 3 日：

```bash
node tools/repro.ts FE-06
```

```text
FE-06 重現  一筆壞資料，整頁空白
      #root 是空的
```

壞的是一筆 Seoul 的預約。消失的是整個排程板，包括另外兩間會議室、訂房表單，還有可以換回昨天的按鈕。怡君只能重新整理。

這是 React 刻意的選擇：元件在渲染途中丟出例外，又沒有人接，就把整棵樹從畫面移除。理由是，留著一份不知道對不對的畫面，可能比空白更糟；例如把訊息送錯人、把金額顯示錯。

[Ch 10](./10-runtime-validation.md) 在資料進門時擋下了這一筆，但也說過那只是少了一個觸發的來源。下一個來源可能是新功能的一個 `undefined`、第三方元件的錯。這一章處理的是：**真的壞掉時，讓它只壞一塊**。所以本章的實驗都沒有疊上 Ch 10 的修改。

## 先建立直覺

家裡的配電箱。

- **只有一個總開關**：吹風機短路，冰箱、電燈、網路一起斷。
- **每個房間一個分路開關**：吹風機短路，浴室沒電，冰箱照常。

```
         ┌─ 分路：廚房   ── 冰箱、電鍋
總開關 ──┼─ 分路：客廳   ── 電燈、網路
         └─ 分路：浴室 ✕ ── 吹風機（短路）
```

跳掉的開關可以扳回來。吹風機還插著，一扳又跳；先拔掉吹風機再扳，才會正常。這件事等一下會用到：**重試之前，要先有東西改變**。

分路也不是越多越好。每個插座一個開關，跳電時你得在一整面牆上找是哪一個。

類比失準的地方：開關跳掉，電流真的停了。錯誤邊界只管**畫面**，它不會撤銷已經送出的請求，也不會清掉已經寫壞的 state。

## 核心：先分類，再決定怎麼處理

「出錯了」其實有三種，處理方式完全不同：

| 種類 | 例子 | 怎麼處理 |
|---|---|---|
| **預期的失敗** | 時段被訂走、欄位沒填、不是你的預約 | 回傳值。是流程的一部分，畫面要告訴使用者怎麼改（[Ch 21](./21-forms.md)） |
| **環境的失敗** | 斷線、後端 500、逾時 | 存成狀態（`failed`），畫面提供重試（[Ch 25](./25-async-race-conditions.md)） |
| **程式的錯** | 讀 `null` 的屬性、資料不符合型別 | 例外。沒有人預料到，交給錯誤邊界 |

判斷句：**寫這段程式時，你想得到它會發生嗎？** 想得到，就該有專屬的畫面和一句話，不要丟例外。

中間那一種最容易被忽略。讓後端對 12 月 3 日回 500，畫面已經有錯誤邊界了：

```text
後端回 500：出錯的區塊 0 塊，標題「12月3日週四」，格子「供應商來訪（淑芬）、專案週報」，主控台 1 個錯誤
```

邊界沒有任何動靜，因為沒有元件在渲染時出錯。標題是新的一天，格子是昨天的，使用者被騙了。**加了錯誤邊界，不等於處理了讀取失敗**。

## 錯誤邊界長什麼樣子

React 目前只有 class 元件能接住渲染時的例外，官方也還沒有函式元件的對應寫法。所以整個 app 只寫這一個 class，之後都用它：

```tsx
export class ErrorBoundary extends Component<Props, State> {
  override state: State = { failed: false };
  static getDerivedStateFromError(): State { return { failed: true }; }

  override componentDidUpdate(prev: Props, before: State) {
    if (this.state.failed && before.failed && changed(prev.resetKeys, this.props.resetKeys)) this.setState({ failed: false });
  }
  retry = () => {
    this.props.onRetry?.();
    this.setState({ failed: false });
  };
  override render() {
    if (!this.state.failed) return this.props.children;
    if (this.props.fallback) return this.props.fallback(this.retry);
    return (
      <div role="alert" className="failed">
        <p>{this.props.name}暫時無法顯示，其他部分可以照常使用。</p>
        <button type="button" onClick={this.retry}>再試一次</button>
      </div>
    );
  }
}
```

> **語法速讀**：class 元件把 state 放在 `this.state`，用 `render()` 回傳畫面。`static getDerivedStateFromError` 在底下的元件丟例外時被 React 呼叫，回傳新的 state。`override` 是 TypeScript 的標記，表示這個方法來自父類別，名稱打錯會報錯。

三個細節：

- 文字說了三件事：哪一塊壞了、其他還能用、可以怎麼做。沒有把 `error.message` 印出來，那是給工程師看的，也可能帶出內部資訊。
- `role="alert"` 讓報讀軟體念出來，因為原本的內容憑空消失了。
- `getDerivedStateFromError` 要保持純粹，記錄錯誤放在別的地方，下面會談。

不想自己維護的話，社群套件 [react-error-boundary](https://github.com/bvaughn/react-error-boundary) 是 react.dev 也推薦的選擇，屬性名稱和這裡幾乎一樣（本課沒有安裝，未實測）。

## 誰接得到，誰接不到

做十二個元件，按下「動手」後在不同的地方丟出例外（第十二個留到「誰會知道」那一節）：

```bash
node ch29/where.ts
```

```text
渲染｜接住了｜onCaughtError：壞了
effect｜接住了｜onCaughtError：壞了
setState 的更新函式｜接住了｜onCaughtError：壞了
事件處理函式｜畫面照舊｜window error：壞了
setTimeout｜畫面照舊｜window error：壞了
async 函式，await 之後｜畫面照舊｜unhandledrejection：壞了
useTransition 的 async 動作｜接住了｜onCaughtError：壞了
單獨匯入的 startTransition｜畫面照舊｜window error：壞了
useActionState 的動作｜接住了｜onCaughtError：壞了
先 catch，再存進 state 丟出｜接住了｜onCaughtError：壞了
邊界自己的後備畫面｜整頁空白｜onUncaughtError：後備畫面也壞了
```

規則是一句話：**React 正在替這個元件工作時丟出的，才接得到**。渲染、effect、更新函式，都是 React 呼叫你。事件處理函式、計時器、`await` 之後的程式，由瀏覽器呼叫，那時沒有「哪個元件正在渲染」可言。

「畫面照舊」聽起來無害，對使用者卻是**按了沒反應**。排程板就有一個。停在有壞資料的那一天，按「使用率報表」：

```text
按「使用率報表」：報表 0 份，出錯的區塊仍是 1 塊，主控台多了 1 個錯誤
```

報表函式也讀到那筆壞資料，在點擊的處理函式裡丟出例外。邊界接不到，按鈕像壞掉一樣。事件處理函式裡會失敗的動作，要自己 `try`／`catch`，然後把結果說出來。

另外三行值得記住：

- **`useTransition` 給的函式接得到，單獨匯入的 `startTransition` 接不到**。前者屬於某個元件，React 知道該往哪裡找邊界；後者不屬於任何元件。
- **`useActionState` 的動作丟出例外會換掉整塊畫面**，表單和使用者打的字一起消失。可預期的失敗用回傳值。
- **先 `catch` 再存進 state**，讓下一次渲染去丟，就能把事件裡的錯交給邊界。用在「這一塊已經沒辦法用了」的情況，不要用來顯示普通的失敗。

最後一行是遞迴的陷阱：後備畫面自己壞掉，錯誤往上找下一層邊界，沒有就整頁空白。後備畫面要寫得比誰都簡單，不讀 context、不抓資料。

## 切在哪裡：用故障矩陣決定

打包時在每個元件開頭放一個開關，一次弄壞一個，再真的去操作五件事：選時段、填表單、按報表、看清單、換日期。

```bash
node ch29/matrix.ts
```

```text
弄壞的元件：沒有邊界／整頁一個／ch29/app／再包報表（5 件事裡還能做幾件）
ReportButton：0／0／3／4
Header：0／0／3／3
Board：0／0／4／4
BookingForm：0／0／4／4
MyList：0／0／4／4
BoardProvider：0／0／0／0
```

**第二欄和第一欄一樣是零**。整頁包一個邊界，把空白換成一句道歉，使用者還是什麼都不能做。它有用，但只是最後一層。

第三欄是 `ch29/app`，每一塊包一個。板子壞了，仍然可以用表單訂房；表單壞了，仍然看得到誰訂了什麼。

第一列是矩陣抓到的意外：

```text
ch29/app 弄壞 ReportButton 之後，還能做：選時段、填表單、看清單
```

報表按鈕放在標題列裡，它一壞，**換日期也沒了**。每週用一次的功能，帶走了每分鐘都在用的功能。替報表單獨包一層（第四欄），就只損失報表自己。

決定邊界位置的問題於是很具體：

1. **這一塊壞掉時，旁邊的還有用嗎？** 有，中間就該有一道邊界。
2. **不重要的東西，是不是住在重要的東西裡面？** 是，就把不重要的包起來。
3. **少了這一塊，剩下的畫面會不會誤導人？** 會，就要一起壞。結帳頁的總額算不出來時，不該還能按付款。

第三題讓邊界不能無限切細。官方文件的例子是：聊天清單包一層，每則訊息包一層，每個大頭貼就不必。

最後一列 `BoardProvider` 是零：提供資料的那一層壞了，底下全都沒有資料可用。這裡靠最外層的邊界顯示「排程板打不開」和重新載入的按鈕。

## 恢復：不要讓它一直壞著

最容易漏掉的一步。比較兩種邊界，一種只會等人按「再試一次」：

```bash
node ch29/recover.ts
```

```text
不會重設｜換到有壞資料的 12/3｜會議室時段暫時無法顯示
不會重設｜換回 12/2｜會議室時段暫時無法顯示
不會重設｜再到 12/3｜會議室時段暫時無法顯示
不會重設｜阿哲把那筆資料修好｜會議室時段暫時無法顯示
ch29/app｜換到有壞資料的 12/3｜會議室時段暫時無法顯示
ch29/app｜換回 12/2｜板子正常，2 筆預約
ch29/app｜再到 12/3｜會議室時段暫時無法顯示
ch29/app｜阿哲把那筆資料修好｜板子正常，3 筆預約
```

第一種邊界，怡君換回資料正常的 12 月 2 日，板子還是壞的。邊界的 `failed` 是它自己的 state，日期換了，沒有人去改它。

`resetKeys` 告訴邊界「這一塊靠哪些資料」。任何一個換了，就值得再試一次，就像先拔掉吹風機再扳開關：

```tsx
function Blocks() {
  const { date, rooms, bookings, reload } = useBoard();
  const data = [date, rooms, bookings];
  return (
    <>
      <ErrorBoundary name="日期與搜尋" resetKeys={data}><Header /></ErrorBoundary>
      <main>
        <ErrorBoundary name="會議室時段" resetKeys={data} onRetry={reload}><Board /></ErrorBoundary>
```

放進 `bookings` 的效果在最後一行：阿哲在後端修好那筆資料，即時通知進來、重抓、陣列換新，板子**自己**回來了。怡君什麼都不必按。

`componentDidUpdate` 裡多檢查一個 `before.failed`，是為了避免「換日期的同一次更新剛好壞掉」時，立刻重設又壞一輪。

### 為什麼不用 `key={date}`

[Ch 13](./13-mini-react-reconciliation.md) 說過，換 `key` 會整個重建，用在這裡也能清掉 `failed`。代價是**每次換日期都重建整塊板子**，包括沒壞的時候。鍵盤使用者停在哪一格、捲到哪裡，全部歸零。`resetKeys` 只在已經壞掉時才有動作。

### 重試時，讓失敗的東西真的重來

按「再試一次」只是再渲染一次。如果元件讀的是快取裡那個已經失敗的 Promise，再渲染一百次都一樣：

```text
失敗的 Promise 留著：按兩次再試，標題出現 0 次；先丟掉快取：出現「週會」
```

所以 `ErrorBoundary` 留了 `onRetry`，板子的重試會順便 `reload()`。搭配 Suspense 時更要注意：讀取中歸 `<Suspense>`，失敗歸外面的 `<ErrorBoundary>`，成對出現，重試時由邊界負責清掉快取。Promise 怎麼快取，在 [Ch 28](./28-suspense-concurrency.md)。

疊上這章的修改：

```bash
node tools/repro.ts FE-06 --overlay ch29/app --expect-fixed
```

```text
FE-06 沒有重現  一筆壞資料，整頁空白
      其餘畫面還在
0/1 條重現
```

## 誰會知道：三個回呼

使用者看到一句道歉，團隊要另外知道。`createRoot` 收三個回呼，它們就是前面那張表最右欄的來源：

```tsx
createRoot(root, {
  onCaughtError: (error, { componentStack }) => …,     // 有邊界接住
  onUncaughtError: (error, { componentStack }) => …,   // 沒有人接，整棵樹被移除
  onRecoverableError: (error, { componentStack }) => …, // React 自己救回來了
});
```

不給的話，正式版的預設行為不一樣：沒接住的會送到 `window` 的 `error` 事件；**接住的只有 `console.error`**。

這個差別很重要。很多錯誤監控只聽 `window` 的 `error`。加了邊界之後，畫面變好了，監控上的錯誤數也變少了，看起來像修好了，其實是**看不到了**。邊界和 `onCaughtError` 要一起上。送到哪裡、怎麼把壓縮過的堆疊還原，留給 [Ch 42](./42-error-monitoring.md)。

（react.dev 的 Component 頁仍寫著，開發版會把接住的錯誤再送到 `window`。19.3.1 開發版實測沒有，只有 `onCaughtError`。）

第三個回呼的例子：

```text
只壞一次的渲染（Transition）｜畫面照舊｜onRecoverableError：Minified React error #520; visit https://react.dev/errors/520 for the full message or use the non-minified dev environment for full errors and additional helpful warnings.
渲染壞掉時，React 先後試了 2 次才放棄
```

React 遇到渲染錯誤，會先同步重來一次，第二次成功就當沒事，只通知你。使用者沒感覺，但它代表某個元件的渲染不純（[Ch 15](./15-render-and-commit.md)），兩次結果不同。伺服器產生的 HTML 和瀏覽器對不上時，也走這個回呼（[Ch 31](./31-ssr-hydration-streaming.md)）。

## 對比與取捨

| 做法 | 使用者看到 | 代價 | 適合 |
|---|---|---|---|
| 不包 | 整頁空白 | 無 | 不要這樣上線 |
| 整頁一個 | 一句道歉 | 幾行 | 一定要有的最後一層 |
| 每個區塊一個 | 其他區塊照常 | 要想清楚每塊依賴什麼 | 大多數 app 的主力 |
| 每一筆一個 | 只少那一筆 | 要設計「少了一筆」怎麼呈現 | 清單、聊天、儀表板 |
| 路由的錯誤元素 | 外框還在，那一頁說明 | 粒度綁在頁面 | 多頁 app（[Ch 27](./27-routing.md)） |
| 元件裡 `try`／`catch` | 看你怎麼寫 | 接不到子元件的例外 | 事件處理函式 |

最後一列常見的誤用是在渲染裡寫 `try { return <Board /> } catch …`。`<Board />` 只建立了描述（[Ch 12](./12-mini-react-elements.md)），`Board` 函式要等 `return` 之後才被 React 呼叫，那時早就離開 `try` 了。

## 踩雷集錦

1. **後備畫面回傳 `null`**：那一塊無聲消失，使用者以為本來就沒有。Seoul 那一列不見，比顯示「讀不出來」更糟，會有人以為公司少了一間會議室。
2. **邊界和會壞的東西寫在同一個元件**：邊界只接得到**底下**的元件。在 `App` 的函式內容裡計算出錯，包在 `App` 回傳值裡的邊界救不了它。
3. **重試沒有上限地自動執行**：把 `retry()` 放進計時器，資料沒變就會一直壞、一直重抓。自動重試要有次數與間隔，或像 `resetKeys` 一樣等東西改變。
4. **為了交給邊界，把驗證失敗也用例外丟出**：衝突、欄位錯誤會換掉整個表單，使用者打的字消失。
5. **上線後才發現後備畫面有錯**：它平常不出現，沒有人看過。測試裡要故意弄壞一次。
6. **以為邊界會還原 state**：重試之後，元件重新建立，元件自己的 state 沒了；放在外面的 store 或 context 還是壞的那一份。壞資料住在哪裡，就要從哪裡換掉。

## 進階：最後一道防線

邊界是 React 的功能，前提是 React 有在跑。下面兩種情況，再多邊界也沒用：腳本沒有下載到（部署後舊檔名消失、公司防火牆擋住），或錯誤發生在所有邊界之外。畫面都是一片白。

解法放在 `index.html`，不靠 JavaScript：

```html
<style>
  #down { display: none; }
  #root:empty + #down { display: block; padding: 40px 20px; visibility: hidden; animation: down 0s 5s forwards; }
  @keyframes down { to { visibility: visible; } }
</style>
<div id="root"></div>
<div id="down">
  <h1>排程板打不開</h1>
  <p>已經訂好的預約不受影響。請<a href="">重新載入</a>；還是不行的話，請打分機 1200 找行政。</p>
</div>
```

> **語法速讀**：`:empty` 選到沒有任何內容的元素，`+` 選到緊鄰的下一個兄弟。動畫長度 0 秒、延遲 5 秒，`forwards` 讓它停在最後的樣子，效果就是「五秒後變成看得見」。

React 一畫出東西，`#root` 就不是空的，說明立刻消失。整棵樹被移除時，`#root` 又變空，五秒後它回來：

```bash
node ch29/blank.ts
```

```text
正常：1 秒後沒有說明，6 秒後沒有說明
渲染時出錯，沒有邊界：1 秒後沒有說明，6 秒後有說明
腳本 404：1 秒後沒有說明，6 秒後有說明
```

五秒是本課選的，網路慢的使用者下載腳本也需要時間，太短會嚇到人。說明裡給了一條不靠這個網頁的路（分機），因為這時網頁上的任何東西都不能指望。

它只能告訴使用者，不會告訴你。要讓團隊知道「有多少人看到白畫面」，得從外面觀察：伺服器送出了 HTML，卻沒有收到後續的 API 請求。

## 動手練習

1. **把邊界切到一列**。現在一筆壞資料會讓整塊板子消失，其實只有 Seoul 有問題。改 `Board.tsx`，讓 Taipei 和 Tokyo 照常使用，並決定 Seoul 那一列要寫什麼。

   <details>
   <summary>參考解答</summary>

   ```tsx
   <ErrorBoundary key={r.id} name={r.name} resetKeys={[bookings]} fallback={() => (
     <div className="row" role="row" aria-rowindex={i + 2}>
       <span className="room" role="rowheader">{r.name}</span>
       <span role="gridcell" className="failed" style={{ gridColumn: "2 / -1" }}>{r.name} 的時段讀不出來，請先不要訂這一間</span>
     </div>
   )}>
     <Row … />
   </ErrorBoundary>
   ```

   ```text
   一列一個邊界：還能用 taipei、tokyo；另一列寫「Seoul 的時段讀不出來，請先不要訂這一間」
   ```

   三個重點。`key` 要移到最外層的邊界上。後備畫面仍要符合 grid 的結構，裡面不能直接放 `<div role="alert">`（[Ch 22](./22-accessible-widgets.md)）。文字要阻止錯誤的推論：空白的一列看起來就像「整天都空著」。

   再切到每一筆預約可以嗎？可以，但那筆預約不知道該畫在哪個時間，因為壞的正是時間。少一塊卻不說，使用者會去訂那個其實有人的時段。一列是這裡最細的合理粒度。

   </details>

2. **分類**。以下各屬於哪一種失敗，該怎麼呈現：(a) 取消預約時，後端回 `E-4030`「不是你的」；(b) 圖表套件在某些寬度下丟例外；(c) 使用者的登入過期，所有請求回 401；(d) 翻譯檔少了一個鍵。

   <details>
   <summary>參考解答</summary>

   - (a) 預期的。在那筆預約旁邊說明。v1 的 `MyList` 直接 `cancelBooking(id).then(reload)`，失敗時沒有任何反應，正是「事件處理函式接不到」的那一類。
   - (b) 程式的錯，交給邊界，並提供同樣數字的文字版當後備畫面。
   - (c) 環境的，但每一塊都會遇到。在請求的共用函式處理，導去登入，不要讓五個區塊各顯示一次失敗。
   - (d) 看得到，也不該讓畫面壞掉。顯示預設語言的文字並回報。為了一個字讓整塊消失，代價不成比例。

   </details>

3. **審查**。同事說「我把全站包了一層邊界，錯誤監控的數字掉了八成」。你會問什麼？

   <details>
   <summary>參考解答</summary>

   先問監控聽的是什麼。接住的錯誤預設只進 `console.error`，不會觸發 `window` 的 `error`。很可能錯誤一樣多，只是不再上報。請對方故意弄壞一塊，確認監控收得到，再談數字。

   接著問使用者看到什麼。全站一層的矩陣是整排的零，只是空白換成道歉。最後問有沒有測過後備畫面本身。

   </details>

## 本章重點整理

- 預期的失敗用回傳值，環境的失敗存成狀態，程式的錯才交給邊界。
- 邊界只接得到 React 正在工作時丟出的例外。事件處理函式、計時器、`await` 之後，要自己處理，否則就是「按了沒反應」。
- 切在「壞了這塊，旁邊還有用」的地方；不重要的東西不要能帶走重要的。
- 恢復靠改變：用 `resetKeys` 列出這一塊依賴的資料，重試時要丟掉失敗的快取。
- 加了邊界就要接上 `onCaughtError`，否則錯誤從監控上消失；最外面再放一段不靠 JavaScript 的說明。

## 自我檢核

- [ ] 能說出 React 為什麼選擇移除整棵樹，而不是留著舊畫面
- [ ] 看到一段會丟例外的程式，能判斷邊界接不接得到
- [ ] 能替一個有四個區塊的畫面畫出故障矩陣，並指出該多一道邊界的地方
- [ ] 能解釋按了「再試一次」卻永遠失敗的兩個原因
- [ ] 知道什麼時候不該切更細：剩下的畫面會誤導人的時候

## 延伸閱讀

- **[Catching rendering errors with an Error Boundary](https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary)** — React 官方文件
  - **讀哪裡**：這一節，以及同頁的 `componentDidCatch`
  - **學到什麼**：官方列出的「接不到」清單，與邊界粒度的建議
  - **前提知識**：讀完本章
- **[createRoot](https://react.dev/reference/react-dom/client/createRoot#error-logging-in-production)** — React 官方文件
  - **讀哪裡**：「Error logging in production」
  - **學到什麼**：三個回呼的完整參數與範例
  - **前提知識**：無
- **[react-error-boundary](https://github.com/bvaughn/react-error-boundary)** — Brian Vaughn
  - **讀哪裡**：README 的 `resetKeys`、`onReset` 與 `useErrorBoundary`
  - **學到什麼**：本章自寫元件的完整版，可以直接採用
  - **前提知識**：看過本章的 `ErrorBoundary`
- **[Error Boundaries](https://reactrouter.com/how-to/error-boundary)** — React Router 官方文件
  - **讀哪裡**：「Nested error boundaries」的兩張表
  - **學到什麼**：錯誤從哪一層丟出，會由哪一層顯示
  - **前提知識**：[Ch 27](./27-routing.md) 的巢狀路由

阿哲修好資料後，板子自己恢復，靠的是那條即時連線。它斷線時會怎樣？斷線期間漏掉的變動，又由誰補上？

→ [Ch 30 — 即時更新：輪詢、SSE 與 WebSocket](./30-realtime-updates.md)
