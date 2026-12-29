# Ch 28 — Suspense 與並行功能

> **目標**：能替一塊「還沒準備好」的畫面決定該顯示佔位、留著舊內容，還是讓它在背景慢慢算；並能說明 Suspense、Transition、`useDeferredValue` 各自的規則與代價。

> **環境**：`lab/ch28/`、React 19.3.1（正式版，另有註明的除外）、Chromium 161。次數大多可以重現；標「約」的每次略有不同。

## 為什麼需要這個？

到上一章為止，排程板換到沒看過的一天時，是這個樣子：

```text
標題「12月3日週四」，格子「空的」，沒有標示讀取中
```

這是 FE-13 修了一半的狀態。[Ch 1](./01-one-click-overview.md) 錄到的是標題配上前一天的預約；[Ch 26](./26-server-state-cache.md) 之後，舊資料不會再混進來，格子變成空的。空的看起來就是「整天都沒人訂」。怡君會按下 Tokyo 14:00，填完表單送出，才知道那裡早就有人。

這段空窗有三種處理：

- 換成佔位的畫面，寫明正在讀。
- 留著舊的畫面，標示正在更新，新的好了再一次換過去。
- 標題先換，格子慢一步。

三種都有人用，也都有專門的 React API。差別不在語法，在**使用者這段時間看到的東西對不對**。這一章先弄懂機制，再替換日期選一種。

## 先建立直覺

服飾店要換櫥窗。

**拉上布幕**。先把布幕拉起來，寫上「換季中」，換好再打開。路人知道裡面正在換，但這段時間什麼都看不到。

**在後面的房間佈置**。櫥窗維持原樣，店員在後面把下一季的整組模特兒擺好，一次推出來。路人不會看到空的櫥窗，可是這段時間看到的是舊款。店員在後面忙到一半有客人上門，可以放下手邊的事先去招呼。

```
 拉布幕     舊 ─▶ ▒▒ 換季中 ▒▒ ─▶ 新          Suspense 的 fallback
 後面佈置   舊 ───────────────▶ 新            Transition
                └ 可以被打斷、可以重來
```

類比失準的地方：後面的房間沒有多請人。佈置和招呼客人是**同一個店員**（主執行緒），所以總工作量沒有變少，只是客人來的時候不必等。

## 核心：Suspense 的合約

一個元件需要資料，資料還沒到。它不回傳「讀取中」的畫面，而是告訴 React「我還不能畫，等這個 Promise」。離它最近的 `<Suspense>` 就先顯示 `fallback`：

```tsx
<Suspense fallback={<p>讀取中</p>}>
  <Rows />
</Suspense>

function Rows() {
  const rows = use(cached());        // 還沒到就停在這一行，下面不會執行
  return <ul>{rows.map((b) => <li key={b.id}>{b.title}</li>)}</ul>;
}
```

> **語法速讀**：`use(promise)` 讀出 Promise 的結果。和其他 hook 不同，它可以放在 `if` 裡，但不能放在 `try…catch` 裡。

「停在這一行」怎麼做到？JavaScript 的函式不能暫停再繼續。答案是 `throw`。自己寫一個最小的版本就清楚了：

```ts
type Tracked<T> = Promise<T> & { at?: "done" | "bad"; value?: T; why?: unknown };
function read<T>(p: Tracked<T>): T {
  if (p.at === "done") return p.value as T; // at 是 done 時一定寫過 value
  if (p.at === "bad") throw p.why;
  p.then((v) => { p.at = "done"; p.value = v; }, (e) => { p.at = "bad"; p.why = e; });
  throw p;
}
```

沒到就把 Promise 丟出去，React 在外面接住，等它有結果，再把元件**從頭執行一次**。第二次來，結果已經記在 Promise 身上，就順利走完。`use` 做的事類似，記號欄位叫 `status`、`value`、`reason`，它丟出去的東西是 React 內部用的，不要去接。

```bash
node ch28/contract.ts
```

```text
use＋快取的 Promise：0.7 秒內 1 個請求，畫面「專案週報、供應商來訪」，Rows 開始 3 次、走完 1 次，初始值函式 3 次
自己寫的 read()：0.7 秒內 1 個請求，畫面「專案週報、供應商來訪」，Rows 開始 3 次、走完 1 次，初始值函式 3 次
```

`Rows` 開始了三次，只有最後一次走完。注意最後的數字：`useState` 的初始值函式也跑了三次。元件還沒掛上就停住時，React **不保留任何 state**，下一次完全重來。

### 所以 Promise 不能在渲染裡新建

把這條規則套到最直覺的寫法：

```tsx
const rows = use(load());      // load() 每次呼叫都發一個新請求
```

```text
在渲染裡新建 Promise：0.7 秒內超過 10 個請求，畫面「讀取中」
開發版的主控台：沒有訊息
```

第一次執行發了請求、停住。請求回來，元件從頭執行，又呼叫一次 `load()`，得到一個**新的**、還沒完成的 Promise，再停住。永遠如此。這和 [Ch 17](./17-effects.md)「每次渲染都是新物件」是同一種病，症狀換成打爆後端。

React 有一條開發版警告（`A component was suspended by an uncached promise`），但它只在同一輪渲染裡比對得出來時才會出現。真的走網路的這個例子，0.7 秒內沒有任何提醒。

Promise 要放在渲染外面，同一份資料每次拿到**同一個**。來源有幾種：查詢快取（TanStack Query 的 `useSuspenseQuery`）、路由的 loader（[Ch 27](./27-routing.md)）、伺服器傳下來的（[Ch 32](./32-server-components.md)）。自己用一個 `Map` 也行，但要處理失效，失敗的 Promise 也會留在裡面，重試永遠拿到同一個失敗（[Ch 29](./29-error-boundaries.md)）。

`fetch` 寫在 effect 裡**不會**啟動 Suspense。React 只認得渲染途中停下來的元件。

## 底層機制：兩種更新，兩種等法

同一個元件停住了，React 接下來怎麼做，取決於**這次更新是怎麼觸發的**：

```
                       元件停住了
                           │
          ┌────────────────┴────────────────┐
   一般更新（setState）              Transition 更新
          │                                 │
   立刻提交，停住的那塊             先不提交，舊畫面留著
   換成 fallback                    資料到了從頭再算，一次換過去
          │                                 │
   使用者馬上看到反應               pending 是 true，由你決定怎麼標示
```

**Transition** 用 `startTransition` 標記，意思是「這次更新不急」：

```tsx
const [pending, start] = useTransition();
start(() => setDate(next));
```

它改變兩件事。一是上圖的等法。二是渲染可以被打斷：[Ch 14](./14-mini-react-hooks.md) 量過，React 只有在這類更新才會每隔幾毫秒讓出主執行緒，中途有更急的事，就丟掉做到一半的草稿。

**`useDeferredValue(value)`** 是同一套機制的另一個入口，用在你拿到的是值、不能去包 `setState` 的時候。它先回傳舊值讓畫面立刻反應，再用新值在背景算一次。

## 換日期該選哪一種？

把五種寫法放在同一個小頁面，各看四件事：

```bash
node ch28/dates.ts
```

```text
寫法｜按下 0.15 秒後（回應要 0.5 秒）｜很快按三次，停在｜回應 30 毫秒時，多久看到｜回到看過的一天
loading 旗標｜標題 03 日，格子「讀取中」，有標示｜05 日｜不到 0.15 秒｜閃過讀取中
Suspense＋key｜標題 03 日，格子「讀取中」，有標示｜05 日｜約 0.3 秒｜直接出現
Transition｜標題 02 日，格子「專案週報、供應商來訪」，有標示｜03 日｜不到 0.15 秒｜直接出現
Transition＋函式更新｜標題 02 日，格子「專案週報、供應商來訪」，有標示｜05 日｜不到 0.15 秒｜直接出現
useDeferredValue｜標題 03 日，格子「專案週報、供應商來訪」，有標示｜05 日｜不到 0.15 秒｜直接出現
```

逐一看：

**`useDeferredValue`**：標題 3 日，格子 2 日。這就是 FE-13，只是多了一個「更新中」的標示。它適合「同一件事的舊版結果」，例如搜尋清單慢半拍；用在換日期，等於請使用者自己記得現在看到的不算數。

**Transition**：標題和格子一起停在 2 日，沒有錯配。[Ch 23](./23-animation.md) 的換日動畫需要這種「日期和資料同一次提交」。但有兩個代價：

- 按下去半秒，標題沒有變。雖然標了「更新中」，怡君仍會懷疑有沒有按到。
- **很快按三次，只前進一天**。`setDate(addDays(date, 1))` 裡的 `date` 來自目前畫面，而畫面一直停在 2 日，三次都算成 3 日。改成函式更新 `setDate((d) => addDays(d, 1))` 才會到 5 日。原本能用的程式，只是包一層 Transition 就開始吃掉點擊。

**拉布幕的兩種**（旗標與 Suspense）：標題立刻換，格子說正在讀，連按正確。沒有一個時刻的畫面是錯的。

選哪一種，問這個問題：**舊內容對使用者還有用嗎？**

| 情況 | 舊內容還有用嗎 | 選擇 |
|---|---|---|
| 換到另一天、另一位客戶、另一筆預約 | 沒有，而且會誤導 | 佔位 |
| 同一天重新抓 | 有，多半一樣 | 留著，不必標示 |
| 搜尋、排序、篩選同一份清單 | 有，過渡時可以參考 | 留著，標示更新中 |
| 換到另一頁，新頁需要一點時間 | 可以繼續看舊頁 | Transition，很久才好時要有進度 |

React 官方文件建議避免把已經顯示的內容換成 fallback，理由是畫面會突然消失。那是好的預設值，但排程板換日期屬於第一列：怡君看著格子做決定，**錯的內容比沒有內容更貴**。

### 為什麼這塊沒有用 `<Suspense>`

表格第三欄還有一個差別。回應只要 30 毫秒時，Suspense 版約 0.3 秒才看到內容。這是刻意的：React [最多每 300 毫秒揭露一次](https://react.dev/reference/react/Suspense#caveats)原本停住的內容，避免好幾塊畫面接連跳出來。整頁第一次載入時這很合理。怡君連續翻日期時，每一天都多等四分之一秒。

第四欄的「閃過讀取中」則是旗標版在實驗頁的缺點：它用 effect 讀快取，回到看過的一天也要先畫一次「讀取中」。Ch 26 的查詢快取在渲染當下就讀得到，沒有這個問題。

所以排程板用**查詢快取＋`loading` 旗標**，拿到兩邊的優點。這是替這塊畫面做的選擇，不代表旗標比較好。Suspense 在這些地方更合適：

- 第一次進入一頁，好幾塊各自要資料，不想每塊寫一次 `if (loading)`。
- 程式碼還沒下載完，`lazy` 靠它顯示佔位（[Ch 35](./35-code-splitting.md)）。
- 伺服器先送外殼、慢的部分稍後補上（[Ch 31](./31-ssr-hydration-streaming.md)）。旗標做不到這件事。

用了 Suspense 又想在換日期時顯示佔位，要加 `key={date}`，告訴 React 這是另一份內容。順帶一提，包在 Transition 裡也一樣：新的邊界不算「已經顯示的內容」，它的 fallback 會直接出現。

## 接進排程板

`ch28/app` 改三個檔案。`BoardContext.tsx` 把 `loading` 與 `failed` 放進資料的 context，並把抓會議室的 effect 換成查詢：

```tsx
const { data: rooms = NONE } = useQuery(allRooms, client);
const { bookings, loading, failed, reload } = useBookings(date);
```

`Row.tsx` 在不知道的時候，不畫出可以按的空格：

```tsx
const { bookings, loading, failed } = useData();
const unknown = loading || failed; // 不知道和空著是兩回事：不畫出可以按的空格
const cells = unknown ? [] : toCells(bookings.filter((b) => b.room === room.id));
```

`Board.tsx` 在 `#board` 加上 `aria-busy={loading}`，下方多一行文字說明狀態：

```text
按下 0.15 秒後：標題「12月3日週四」，可以按的格子 0 個，畫面說「正在讀 12月3日週四 的預約…」
板子高度：之前 162、讀取中 162、之後 162
回到看過的一天：供應商來訪（淑芬）、專案週報
讀不到時：可以按的格子 0 個，畫面說「讀不到 12月4日週五 的預約，所以不知道哪裡空著。」
按「再試一次」：出現設計評審
回應 30 毫秒時：不到 0.15 秒看到
```

三個細節：

- **會議室名稱留著**。變的只有預約，外框不動，高度前後都是 162，底下的東西不會跳。
- **灰色長條延後 0.2 秒才淡入**（`waiting.css`）。回應快的時候，使用者看到的是空白一瞬間，不會閃一下灰色。
- **失敗和空白長得不一樣**。[Ch 25](./25-async-race-conditions.md) 算好的 `failed` 終於有人顯示，而且附上再試一次。

```bash
bash ch28/run.sh        # 最後一段把九個 overlay 疊起來，重跑 13 條
```

```text
FE-13 沒有重現  換日期的空窗裡，標題是新的一天，格子是舊的一天
      標題「12月3日週四」，格子「空的」，有標示讀取中
```

九個 overlay 疊在一起，13 條剩下 FE-05、06、07、10、12 五條。

## 算得慢，也是一種「還沒準備好」

前面等的是網路。另一種等是**渲染本身太慢**。做一個 60 間會議室的搜尋，每一列故意花 1 毫秒，快速打六個字：

```bash
node ch28/search.ts
```

```text
寫法｜最慢的一次按鍵｜全部打完到清單正確｜List 開始｜提交｜中途放棄｜Row 執行
直接更新｜約 0.3 秒｜約 0.3 秒｜6｜6｜0｜約 300
useDeferredValue｜不到 0.1 秒｜約 0.2 秒｜6｜1｜5｜約 200
startTransition｜不到 0.1 秒｜約 0.2 秒｜6｜1｜5｜約 200
useDeferredValue，清單沒包 memo｜約 0.4 秒｜約 0.4 秒｜7｜7｜0｜約 400
```

「最慢的一次按鍵」是從按下到字出現在輸入框。直接更新時，每個字都要等前面的清單算完，最後一個字等了約 0.3 秒，手感就是卡。

中間兩種把輸入框和清單分開：輸入框立刻更新，清單在背景算。算到一半又有新的字，就丟掉重來。六次開始，五次放棄，只提交最後一次。

最後一列是最常見的失敗。`useDeferredValue` 讓清單拿到舊值，但父元件更新時，沒有包 `memo` 的清單照樣跟著重跑（[Ch 15](./15-render-and-commit.md)），等於每個字算一次舊的，最後再算一次新的，比什麼都不做還慢。

```tsx
const later = useDeferredValue(text);
return <><input value={text} … /><MemoList query={later} /></>;   // 舊值沒變，memo 才跳得過
```

輸入框自己的 state **不能**放進 Transition，字會慢半拍甚至跳動。所以 `startTransition` 版需要兩份 state：`text` 給輸入框，`query` 給清單。

### 它沒有讓工作變少

```text
-- 只打一個 r（60 列都符合），打完就停
直接更新：Row 執行 60 次
useDeferredValue：Row 執行 60 次
```

工作量一模一樣。前面看起來省下的一百多次，是因為有五份中間結果沒有人要，做到一半就丟了。慢慢打字的人，一次都省不到。

所以順序是：先讓工作變少（[Ch 18](./18-context-external-store.md) 的拆 context、[Ch 38](./38-performance-profiling.md) 的只畫看得見的），還是慢，才用這兩個把它排到後面。排程板的搜尋在 Ch 18 之後打一個字重算 0 格，用不到它們。

另外一個限制：React 只能在**元件與元件之間**讓出。單一元件裡有一段 200 毫秒的計算，包了 Transition 一樣會卡 200 毫秒。

## 對比與取捨

| 工具 | 等待時使用者看到 | 代價 | 用在 |
|---|---|---|---|
| `loading` 旗標 | 你畫的任何東西 | 每個地方都要記得判斷 | 一塊畫面、一份資料 |
| `<Suspense>` | fallback | 資料要有穩定的快取；快的回應也可能等到 0.3 秒 | 首次載入、`lazy`、串流 |
| `startTransition` | 舊畫面＋`pending` | 觸發的地方看不出反應；讀 state 的處理函式會拿到舊值 | 換頁、換分頁籤 |
| `useDeferredValue` | 這一塊慢半拍 | 要配 `memo`；**不減少請求** | 清單跟著輸入框 |
| 防抖 | 停手之後才動 | 固定的延遲，快的裝置也一樣慢 | 減少請求（配 Ch 25 的取消） |

## 踩雷集錦

1. **邊界放得太外面**。整個 app 只有一個 `<Suspense>`，任何一塊停住，標題列和表單一起消失，焦點也沒了。邊界要包住「一起出現才有意義」的範圍。
2. **邊界放得太細**。十塊各自轉圈、各自跳出來，畫面一直在動。同一個區塊的幾份資料用同一個邊界。
3. **在同一個元件裡依序 `use(getA())`、`use(getB())`**，而請求是呼叫時才送出：第一個停住，第二個根本還沒執行，變成一前一後的瀑布。先把兩個都啟動，再讀。
4. **fallback 的高度和內容不同**。一行「讀取中」換成 60 列，底下的東西全部往下跳。
5. **`await` 之後的更新**。`startTransition(async () => { await save(); setX(…); })`，後面的 `setX` 已經不在 Transition 裡，要再包一次（[Ch 21](./21-forms.md) 的表單就這樣寫）。這是官方列為待修的已知限制。
6. **外部 store 的更新不能是 Transition**。`useSyncExternalStore` 一變就同步重畫，遇到停住的元件會直接跳出 fallback（Ch 27 實測過）。要留住舊畫面，觸發的那個 state 得放在 React 裡。

## 進階：再往深一層

### 多個 Transition 會不會互相等

一塊慢的、一塊快的，各有自己的 `useTransition`：

```bash
node ch28/others.ts
```

```text
-- 慢的要 0.8 秒，快的要 0.1 秒，先按慢的
隔 0.05 秒再按快的：快的約 0.2 秒出現，慢的約 0.8 秒出現
同一段程式裡一起觸發：慢的約 0.8 秒出現，快的約 0.8 秒出現
```

分開觸發時不互相等。這是 [19.3 的改變](https://react.dev/blog/2026/09/09/react-19-3)：更新紀錄寫著各個 Transition 獨立渲染，慢的不再拖住不相干的。react.dev 的 `useTransition` 頁到 2026-12-29 仍寫「目前會把進行中的 Transition 綁成一批」，和實測不符，以更新紀錄為準。

第二行是容易漏掉的例外。**同一個事件裡**觸發的，仍然算同一批，一起等最慢的那個。一個按鈕同時更新兩塊面板，想讓快的先出現，就給慢的那塊一個新的 `<Suspense>` 邊界，讓它顯示自己的 fallback。

照更新紀錄的說法，19.2 以前兩種情況都會互相等（本課沒有裝舊版實測）。升級時，靠「兩塊剛好一起出現」的畫面會變得有先後。

### `<Activity>`：藏起來，但不丟掉

切換檢視時，`{open && <Filters />}` 會把整棵子樹移除，打到一半的字也沒了。`<Activity mode="hidden">` 改用 `display: none` 藏起來：

```text
-- 打字、加一，切走再切回來
條件渲染：切走時 DOM 不見了；回來後備註「」、數字 0；effect 訂閱 → 退訂 → 訂閱
<Activity>：切走時 DOM 還在；回來後備註「帶投影片」、數字 1；effect 訂閱 → 退訂 → 訂閱
```

state 和 DOM 都留著，effect 照樣清理，所以藏起來的畫面不會佔著即時連線。它也能預先準備：一開始就是 `hidden` 的內容會用低優先順序渲染，裡面用 Suspense 讀的資料會先抓，用 effect 抓的不會。

代價是記憶體，以及「回來時看到的是離開前的樣子」有時是錯的。訂完一間會議室，表單就該是空的。適合分頁籤與返回清單，不適合每次都該從頭開始的畫面。影片這類 DOM 自己會動的東西，藏起來也不會停，要在 effect 的清理裡暫停。

## 動手練習

1. **放邊界**。會議室詳細頁有：名稱與容量（快）、今天的預約（快）、過去一年的使用統計（慢，3 秒）、推薦的替代會議室（中等，而且常常失敗）。畫出 `<Suspense>` 的位置，並說明理由。

   <details>
   <summary>參考解答</summary>

   ```
   <Suspense fallback={整頁的骨架}>        名稱、容量、今天的預約：一起出現才有意義
     <RoomInfo /> <Today />
     <Suspense fallback={統計圖大小的灰塊}>  慢，不要拖住上面
       <YearStats />
     </Suspense>
     <ErrorBoundary fallback={null}>       可有可無，失敗就不顯示
       <Suspense fallback={null}><Alternatives /></Suspense>
     </ErrorBoundary>
   </Suspense>
   ```

   判斷用兩個問題：少了它，其餘的還有用嗎？它出現時會不會把別人推開？替代會議室放在最底下，用 `null` 當佔位才不會推到別人。放在中間，就要留好高度。

   </details>

2. **連按會吃掉點擊的還有誰**。`setDate(addDays(date, 1))` 在 Transition 裡會出錯。下面哪些也有同樣的問題？(a) `start(() => setPage(3))`；(b) `start(() => setItems([...items, x]))`；(c) `start(() => setOpen(!open))`。

   <details>
   <summary>參考解答</summary>

   (b) 和 (c)。它們都用畫面上的舊值算新值，而 Transition 期間畫面一直是舊的。快速加兩筆只剩最後一筆；按兩下切換，兩次都算出同一個結果。改成 `setItems((old) => [...old, x])` 與 `setOpen((o) => !o)`。

   (a) 沒問題，新值和舊值無關。

   一般的更新比較少遇到，因為每次點擊之後 React 會同步更新完，下一次點擊讀到的已經是新值。所以替既有程式加上 Transition 時，要把包進去的每個 `setState` 檢查一遍。

   </details>

3. **替需求選工具**，說明等待時使用者看到什麼：(a) 報表的程式碼按下才下載；(b) 一萬列的表格按欄位排序，要算 300 毫秒；(c) 按「儲存」後等後端；(d) 地址輸入框的建議清單，每次都要問後端。

   <details>
   <summary>參考解答</summary>

   - (a) `lazy`＋`<Suspense>`，fallback 放在報表要出現的位置，按鈕保留。
   - (b) 先問能不能只畫看得見的列。還是慢，就用 Transition，舊的順序留著、標題列顯示更新中。要留意 300 毫秒如果是**一次** `sort`，它不能被打斷，Transition 沒有用，要搬到 Web Worker 或請後端排。
   - (c) 都不是。這是寫入，用 `useActionState` 的 `pending`（Ch 21）。
   - (d) 防抖減少請求，加上取消或只認最後一個（Ch 25）；清單可以用 `useDeferredValue` 或 `placeholderData` 留住上一份建議。只用 `useDeferredValue` 的話，每個字還是會送一個請求。

   </details>

## 本章重點整理

- Suspense 的合約是「沒準備好就交出 Promise，有結果再從頭執行」。所以 Promise 必須來自渲染外面的快取。
- 一般更新遇到停住會顯示 fallback；Transition 會留著舊畫面等。選哪一種，看舊內容對使用者還有沒有用。
- 換日期用佔位，因為配上新標題的舊格子會讓人訂錯。「不知道」不可以畫成「空著」。
- Transition 與 `useDeferredValue` 讓輸入保持流暢，不會減少工作，也不會減少請求。
- 包進 Transition 的更新，要用函式更新；同一個事件裡的 Transition 會一起等。

## 自我檢核

- [ ] 能用 `throw` 解釋 Suspense 怎麼讓元件「停住」
- [ ] 看到 `use(fetch(…))`，能說出會發生什麼、為什麼開發時可能沒有警告
- [ ] 能替一塊會換內容的畫面，在佔位與留舊之間做選擇並說出理由
- [ ] 能解釋 `useDeferredValue` 沒有配 `memo` 為什麼更慢
- [ ] 有人說「用並行功能讓它變快」，能指出哪一種慢它救不了

## 延伸閱讀

- **[`<Suspense>`](https://react.dev/reference/react/Suspense)** — React 官方文件
  - **讀哪裡**：Caveats 與「What activates a Suspense boundary」，再看「Preventing already revealed content from hiding」
  - **學到什麼**：300 毫秒的揭露間隔、哪些東西會啟動邊界；官方偏好留住舊畫面的理由，可以和本章換日期的結論對照
  - **前提知識**：讀完本章
- **[`use`](https://react.dev/reference/react/use)** — React 官方文件
  - **讀哪裡**：「Caching Promises for Client Components」那段說明
  - **學到什麼**：快取函式該長什麼樣子，以及替 Promise 先寫好 `status` 可以少一次等待
  - **前提知識**：看過本章自己寫的 `read()`
- **[`useDeferredValue`](https://react.dev/reference/react/useDeferredValue)** — React 官方文件
  - **讀哪裡**：「How does deferring a value work under the hood?」與和防抖、節流的比較
  - **學到什麼**：背景渲染什麼時候重來；為什麼它沒有固定的延遲
  - **前提知識**：[Ch 15](./15-render-and-commit.md) 的 `memo`
- **[`<Activity>`](https://react.dev/reference/react/Activity)** — React 官方文件
  - **讀哪裡**：「Pre-rendering content that's likely to become visible」與 Troubleshooting
  - **學到什麼**：預先渲染的條件，以及藏起來的影片為什麼還在播
  - **前提知識**：[Ch 17](./17-effects.md) 的清理

等得到和等不到都有畫面了。還有第三種情況：資料到了，程式在畫它的時候出錯。現在的排程板遇到這種事，整頁會變成一片空白。

→ [Ch 29 — 錯誤邊界與局部失敗](./29-error-boundaries.md)
