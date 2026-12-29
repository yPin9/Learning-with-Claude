# Ch 26 — 伺服器狀態與快取

> **目標**：分得出哪些 state 其實是後端資料的副本；能用快取管理它的新舊，設計不會抓錯的 key，並做出失敗時回得來的樂觀更新。

> **環境**：`lab/ch26/`、React 19.3.1（正式版）、@tanstack/react-query 5.108.10、Chromium 161。請求次數可以重現，標「約」的秒數每次不同。

## 為什麼需要這個？

上一章把順序修對了。現在看浪費。做三個小元件，分別顯示今天有幾筆、有哪些、我訂了幾筆。三個人寫，各自用一個 effect 抓資料：

```bash
node ch26/requests.ts
```

```text
寫法｜打開｜三個元件都有資料｜到 12/3｜回 12/2｜回來時馬上有資料｜切回分頁
各自寫 effect｜3 個｜約 0.6 秒｜3｜3｜否｜0
```

同一份資料要了三次。後端每個回應是 0.2 秒，三個元件卻要 0.6 秒才到齊：網址相同的請求，Chromium 一次只放一個去後端，其餘排隊等它（[設計文件](https://chromium.org/developers/design-documents/network-stack/http-cache)說明了這把鎖）。看過的 12/2，回頭又要重等。

常見的補救是把資料提升到共同的父元件，或放進 context，讓一個人抓、大家用。排程板 v1 就是這樣。請求少了，但留下另外幾個問題沒有人回答：這份資料放多久了？誰負責更新？換日期再回來還在嗎？取消一筆之後，哪些地方要跟著變？

這些問題都來自同一個誤會：把後端的資料當成自己的 state。

## 先建立直覺

機場大廳有一面航班看板。

```
 每個人都去問櫃台            大廳一面看板
 旅客甲 ─▶ 櫃台             櫃台 ──▶ ┌ CI-100  10:20  更新於 10:01 ┐
 旅客乙 ─▶ 櫃台（排隊）              └──────────────────────────────┘
 旅客丙 ─▶ 櫃台（排隊）       甲、乙、丙都看這一面
```

看板有四個性質：

- **大家看同一面**。問一次，所有人受用。
- **寫著更新時間**。10:01 的資料，10:02 看可以，中午看就不行。多舊算舊，每種資料不同。
- **先給你看，再去問新的**。就算舊了，有總比空白好，只要新的來了會換上去。
- **廣播「有異動」時，整面重查**。不必知道改了哪一班。

看板上的字不屬於大廳，真正的航班在塔台。旅客不能拿粉筆改看板，讓飛機提早起飛。

類比失準的地方：機場看板由機場主動推送。瀏覽器的快取大多要自己去問，沒有人會通知你它過期了，除非另外接一條即時連線（[Ch 30](./30-realtime-updates.md)）。

## 核心：兩種 state，兩套規則

| | UI 狀態 | 伺服器狀態 |
|---|---|---|
| 例子 | 搜尋字串、選了哪一格、對話框開著 | 預約、會議室、目前登入的人 |
| 誰擁有 | 這個分頁 | 後端，別人也會改 |
| 你手上的是 | 正本 | 某一刻的副本 |
| 要回答的問題 | 誰要用、放哪裡（[Ch 16](./16-where-state-lives.md)） | 多舊了、何時重抓、誰在共用 |
| 重新整理後 | 消失，通常沒關係 | 再抓一次就有 |

伺服器狀態放進 `useState`，就得自己補上去重、過期、重試、失效、取消。每個元件補一次，每次補得不一樣。把這些事收在一個地方，就是**查詢快取**。

### 自己寫一個

`ch26/mini/cache.ts` 約 80 行，沒有匯入 React。核心是一張表：key 對到一份紀錄，紀錄裡有狀態、抓取函式、誰在看：

```ts
export type Entry<T> =
  | { status: "loading" }
  | { status: "ready"; data: T; at: number }
  | { status: "refreshing"; data: T; at: number }
  | { status: "failed"; error: unknown };
```

四種狀態沿用 [Ch 7](./07-narrowing.md)。`at` 是拿到的時間，看板上的「更新於」。

真正去抓的只有一個函式，三個重點都在裡面：

```ts
async function run<T>(q: Query<T>, restart = false): Promise<void> {
  if (!q.fetcher) return;
  if (q.running) { if (!restart) return; q.running.abort(); }          // 一、已經有人在抓，不再送
  const mine = (q.running = new AbortController()), old = q.entry;
  if (old.status === "ready") put(q, { ...old, status: "refreshing" }); // 二、舊資料留著，狀態改成更新中
  else if (old.status === "failed") put(q, LOADING);
  try {
    const data = await q.fetcher(mine.signal);
    if (mine.signal.aborted) return;                                    // 三、過期的回應不採用
    …
```

元件來登記時，只在「沒有資料、放太久、或被宣告失效」時才呼叫它：

```ts
if (expired(q, staleTime)) void run(q);
```

**`staleTime`** 是「拿到之後多久內算新鮮」。新鮮的直接用，不送請求。過期的**照樣先給你看**，同時在背景重抓，這種做法叫 stale-while-revalidate。

接到 React 只要幾行，用 [Ch 18](./18-context-external-store.md) 的 `useSyncExternalStore`：

```ts
const id = JSON.stringify(key); // 陣列每次渲染都是新的，字串才比得出「沒變」
const subscribe = useCallback((tell: () => void) => cache.watch(key, fetcher, staleTime, tell), [id, staleTime]);
return useSyncExternalStore(subscribe, () => cache.read<T>(key));
```

`subscribe` 變了就退訂再訂閱，所以換日期會自動離開舊的、登記新的。因為邏輯都在 React 外面，行為可以直接在 Node 裡測，`ch26/mini-test.ts` 有 9 項。

### 量一次

```text
寫法｜打開｜三個元件都有資料｜到 12/3｜回 12/2｜回來時馬上有資料｜切回分頁
各自寫 effect｜3 個｜約 0.6 秒｜3｜3｜否｜0
迷你版，staleTime 0｜1 個｜約 0.2 秒｜1｜1｜是｜0
迷你版，30 秒｜1 個｜約 0.2 秒｜1｜0｜是｜0
TanStack，預設｜1 個｜約 0.2 秒｜1｜1｜是｜1
TanStack，30 秒｜1 個｜約 0.2 秒｜1｜0｜是｜0
```

三個元件仍然各自呼叫 `useQuery`，沒有約定誰負責抓，請求自己合併成一個。回到 12/2 時馬上有內容；`staleTime` 是 0 的版本另外在背景確認一次，30 秒的版本連這一次都省了。

最後一欄是 TanStack Query 多做的事：切到別的分頁再回來，它會重抓過期的資料。離開一小時回來的人，第一眼看到舊的，隨即換成新的。

## 換成 TanStack Query

自己寫是為了看懂。正式的 app 用現成的，因為下面這些都要有人維護：

| 行為 | 迷你版 | [TanStack Query 的預設](https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults) |
|---|---|---|
| 新鮮期 `staleTime` | 自己給 | 0，永遠算過期 |
| 沒人看之後保留 | 5 分鐘 | 5 分鐘（`gcTime`） |
| 重抓的時機 | 有人來看、宣告失效 | 再加上切回分頁、恢復連線 |
| 失敗 | 直接失敗 | 重試 3 次，間隔 1、2、4 秒 |
| 內容沒變 | 還是給新物件 | 沿用舊物件（結構共享） |
| 離線 | 失敗 | 暫停，連上再繼續 |

`staleTime` 和 `gcTime` 常被搞混。前者決定**要不要重抓**，後者決定**記憶體裡留多久**。資料可以已經過期、但還留著，這正是「先看舊的」的來源。

排程板的設定在 `ch26/app/src/queries.ts`：

```ts
/** 4xx 再試也一樣，只重試連線問題與 5xx，最多兩次。預設是三次，要等約 7 秒才承認失敗。 */
const retry = (times: number, e: Error) => times < 2 && !(e instanceof RequestFailed && e.status < 500);

export const client = new QueryClient({ defaultOptions: {
  queries: { staleTime: 30_000, retry },
  mutations: { networkMode: "always" }, // 離線時取消要當場失敗，見踩雷 5
} });

/** key 和「怎麼抓」寫在一起，用的人不必自己拼 key。queryFn 用到的變數，key 都要有。 */
export const bookingsOn = (date: string) => queryOptions({
  queryKey: ["bookings", date],
  queryFn: ({ signal }) => getBookings(date, AbortSignal.any([signal, AbortSignal.timeout(10_000)])),
});
export const refetchBookings = () => client.invalidateQueries({ queryKey: ["bookings"] });
```

30 秒與重試兩次是替案例選的：排程板有即時連線會通知變動，輪不到靠過期來更新；而網路真的壞掉時，怡君應該早點知道。實測後端一直回 500，約 3 秒後畫面說「讀不到這一天的預約」。

`useBookings` 的介面不變，用它的元件都不必改：

```ts
export function useBookings(date: string): { bookings: Booking[]; loading: boolean; failed: boolean; reload: () => void } {
  // isLoadingError：從來沒拿到過才算。重抓失敗時舊資料還在，照樣給人看
  const { data, isPending, isLoadingError } = useQuery(bookingsOn(date), client);
  const going = useCanceling();
  const rows = data ?? NONE;
  return { bookings: going.length ? rows.filter((b) => !going.includes(b.id)) : rows, loading: isPending, failed: isLoadingError, reload: refetchBookings };
}
```

（`going` 在樂觀更新那一節說明。）競態也順便解決了：每一天是不同的 key，12/3 的回應只會寫進 12/3 那一格，蓋不到 12/4。

代價是首頁的 JavaScript，gzip 後 95.0 → 105.5 kB。

### 內容沒變，畫面就不動

別人改了一筆，通知進來，重抓。如果改的是別天，這一天的內容其實一樣：

```text
-- 重抓一次，內容沒有變，各元件執行幾次
ch25/app：Board 2 次
ch26/app：Board 0 次
```

上一章的版本每次都拿到全新的陣列，板子重跑。TanStack Query 會把新舊內容逐層比對，一樣的部分沿用舊物件，React 看到同一個參考就不必更新。這叫結構共享（[Ch 4](./04-modern-javascript.md)），只對能轉成 JSON 的資料有效。

## 底層機制：key 是快取的身分證

快取只認 key，不看 `queryFn` 裡寫了什麼。key 漏寫日期會怎樣？

```ts
useQuery({ queryKey: ["bookings"], queryFn: ({ signal }) => load(date, signal), staleTime });
```

```text
-- key 漏寫日期（staleTime 30 秒），換到 12/3
標題 2026-12-03，內容「專案週報、供應商來訪」
```

快取看到同一個 key，資料又還新鮮，就把 12/2 的交出來。沒有錯誤，也不會自己好。規則和 effect 的依賴一樣：**抓取函式用到的每一個變數，都要在 key 裡**。登入的人會影響結果，key 就要有使用者，登出時也要清空快取，否則下一個登入的人會看到上一個人的資料。

key 的順序也有用。失效是照開頭比對的：

```
 ["bookings"]                      invalidateQueries({ queryKey: ["bookings"] })
   ├─ ["bookings", "2026-12-02"]     ├─ 有人在看：馬上重抓
   ├─ ["bookings", "2026-12-03"]     ├─ 沒人在看：標成過期，下次要用再抓
   └─ ["bookings", "2026-12-04"]     └─ 同上
 ["rooms"]                         不受影響
```

由大到小排，就能一次讓一整類失效。所以寫入之後的標準動作是**宣告失效**，不必一個一個通知誰該更新。漏掉一個 key，畫面上就會有一塊停在舊的。

## 樂觀更新：先拿掉，失敗要回得來

取消一筆預約，要不要等後端回應才從畫面消失？[ux_leadership Ch 31](../../product/ux_leadership/31-latency-offline-slo.md) 給過判斷：失敗很少、改回去就沒事、沒有人立刻依賴結果、前端猜得到結果，四個都成立才先說成功。套到排程板：

| 操作 | 可以樂觀嗎 | 理由 |
|---|---|---|
| 取消自己的預約 | 可以 | 只有不是本人才會被拒，畫面上看不到別人的取消按鈕 |
| 改會議主旨 | 可以 | 沒有人跟你搶一個名字 |
| 訂會議室、改時段 | 不可以 | 要和別人搶；訂到了就會去通知客戶 |

「怎麼做」有三種，正常情況下看起來一模一樣。差別在不順利的時候：

```bash
node ch26/optimistic.ts
```

```text
-- 取消週會，失敗
改快取＋快照：客戶簡報 → 週會、客戶簡報
疊一層：客戶簡報 → 週會、客戶簡報
useOptimistic：客戶簡報 → 週會、客戶簡報
```

（箭頭是清單每次提交的內容。）先消失，失敗後回來，三種都對。再看兩個比較難的：

```text
-- 兩筆都取消，週會較慢而且失敗
改快取＋快照：客戶簡報 → （空） → 週會 → 週會、客戶簡報 → 週會
疊一層：客戶簡報 → （空） → 週會
useOptimistic：客戶簡報 → （空） → 週會
```

```text
-- 取消週會，等待時別人改了別筆
改快取＋快照：客戶簡報 → 週會、客戶簡報 → 客戶簡報
疊一層：客戶簡報
useOptimistic：客戶簡報
```

**改快取＋快照**是最多人抄的寫法：先存一份快取的快照，把那一筆從快取刪掉，失敗就整份放回去。第一個情境裡，「客戶簡報」已經成功取消，卻因為週會失敗，被舊快照一起帶回來。第二個情境裡，等待期間的一次重抓，把後端還沒刪掉的週會又寫進快取。兩次都會自己修正，但使用者看到取消過的東西跳回來，會再按一次。

問題出在快取裡混了兩種東西：後端說過的話，和我們的猜測。混在一起之後，誰覆蓋誰就看時間。

**疊一層**把兩者分開。快取只放後端說過的，「正在取消哪幾筆」另外記，畫的時候才扣掉：

```ts
export function useCancel() {
  return useMutation({
    mutationKey: KEY,
    mutationFn: async (b: Booking) => {
      const problem = await cancelBooking(b.id).then(() => null, (e: unknown) => e);
      await refetchBookings(); // 不論成敗都問一次後端。等它回來才算結束，中間不會閃
      // 沒收到成功的回應，不代表沒取消掉。那一筆還在，才是真的失敗。
      if (problem && stillThere(b)) throw problem;
    },
  }, client);
}
/** 正在取消的那幾筆。快取裡還有它們，畫的時候扣掉；失敗時會自己回來。 */
export const useCanceling = () => useMutationState({ filters: { mutationKey: KEY, status: "pending" }, select: (m) => (m.state.variables as Booking).id }, client); // 只有 useCancel 用這個 key
```

> **語法速讀**：mutation 是「會改變後端的操作」。`useMutationState` 列出符合條件的 mutation，`variables` 是呼叫時傳進去的參數。它的型別是 `unknown`，所以要用 `as` 說明，理由寫在後面。

沒有快照，也沒有回滾的程式。操作一結束就不在清單裡，扣掉的那一筆自然回來。格子和右邊的清單都透過 `useBookings` 拿資料，一起更新。

**`useOptimistic`** 是 React 內建的同一個想法：傳入目前的值和一個函式，Action 進行期間畫面顯示函式算出的結果，結束就回到真正的值。底層資料中途變了，React 會用新資料重算一次，所以也通過了兩個難題。它的狀態只在呼叫它的元件裡，格子和清單要一起變，就得放到共同的父元件。

### 結束得太早，成功也會閃

三種都要遵守一件事：**重抓完成之後，才能算結束**。`useOptimistic` 的 Action 如果沒有等：

```text
-- 取消週會，成功
改快取＋快照：客戶簡報
疊一層：客戶簡報
useOptimistic：客戶簡報
useOptimistic，沒等重抓：客戶簡報 → 週會、客戶簡報 → 客戶簡報
```

後端已經刪了，猜測也撤了，快取卻還是舊的。取消成功的那一筆閃回來一下。程式碼的差別只有 `await refetch()` 與 `void refetch()`。

### 失敗要說清楚

```text
-- 取消「週會」，後端回 500
剛按下：格子「客戶簡報（Kevin）」，清單 1 筆，訊息「」
之後：格子「週會、客戶簡報（Kevin）」，清單 2 筆，訊息「「週會」沒有取消成功，還在 10:00–11:00。請再試一次。」
-- 取消「週會」，後端取消了，回應弄丟
剛按下：格子「客戶簡報（Kevin）」，清單 1 筆，訊息「」
之後：格子「客戶簡報（Kevin）」，清單 1 筆，訊息「」
```

第二種情況，瀏覽器收到的是錯誤，後端其實做完了。如果照錯誤直說「沒有取消成功」，就是說謊。`useCancel` 先重抓，看那一筆還在不在，再決定要不要算失敗。這個做法有一個漏洞：連重抓都失敗時，手上只剩舊資料，仍會說沒成功。那時網路多半整個斷了，畫面也還會有其他跡象。

## 對比與取捨

| 做法 | 適合 | 不適合 |
|---|---|---|
| 元件自己用 effect 抓 | 只有一處用、離開就不要 | 同一份資料有兩個以上的地方要 |
| 抓一次放 context | 整個 app 不變的資料，例如登入的人 | 會過期、會依參數變化的資料 |
| 查詢快取 | 互動多、會來回看、別人也會改 | 內容幾乎不變的網站，10 kB 不值得 |
| 路由的 loader（[Ch 27](./27-routing.md)） | 進入頁面時要有的資料 | 頁面停留期間的重抓與共用；可以和快取並用 |
| Server Components（[Ch 32](./32-server-components.md)） | 讀多寫少、資料離伺服器近 | 整天開著、一直變動的畫面 |

後端那一側也有快取，考慮的是一致性與容量，見 [system_design](../../systems/system_design/README.md)。兩層快取的新鮮期會相加：後端快取 60 秒、前端 30 秒，使用者看到的資料最舊可能是 90 秒前的。

## 踩雷集錦

1. **把查詢結果抄進 `useState`**：`useEffect(() => setRows(data), [data])` 等於替副本再做一份副本，重抓之後兩邊對不上。要加工就在渲染時算。唯一的例外是可編輯的草稿，那是刻意的副本，要記下版本（[Ch 25](./25-async-race-conditions.md)）。
2. **用 `keepPreviousData` 避免閃爍**：換 key 時先顯示上一個 key 的資料。換頁碼很合適；用在換日期，就是 FE-13：標題 12/3、格子 12/2。要用就得看 `isPlaceholderData`，把舊內容標出來。
3. **不用 Provider 就少了事件**：把 `client` 直接傳給 hook 很方便，但監聽「切回分頁」與「恢復連線」是 `QueryClientProvider` 啟動的。這裡第一版就漏了，離線被當成一般失敗，重試完顯示讀不到。`queries.ts` 因此自己呼叫一次 `client.mount()`。
4. **離線時 `isPending` 不會結束**：預設在離線時暫停，不會失敗。實測離線換到沒看過的一天，4 秒後仍是「讀取中…」；連上後自己補抓回來。要告訴使用者原因，得另外看 `fetchStatus === "paused"`，[Ch 40](./40-offline-pwa.md) 處理。
5. **離線時的取消看起來像成功**：mutation 預設也會在離線時暫停。這一章的第一版就中了：斷網後按取消，那一筆從清單消失，沒有任何訊息，後端一次請求都沒收到，這時關掉分頁，取消就不見了。`queries.ts` 因此替 mutation 設了 `networkMode: "always"`，讓它當場失敗，畫面會說「沒有取消成功」。想先收下、連上再送也可以，但要把「還沒生效」講出來，[Ch 40](./40-offline-pwa.md) 有一版。
6. **預設重試配上 4xx**：權限不足或找不到，也會重試三次，使用者多等 7 秒才看到同一句話。
7. **每次渲染都 `new QueryClient()`**：快取跟著每次渲染歸零，請求停不下來。放在模組層級，或用 `useState` 的初始函式建立。伺服器端渲染相反，每個請求要一個新的，否則會把甲的資料給乙。

## 進階：再往深一層

### 快取裡該放什麼：連「少了幾筆」一起放

[Ch 10](./10-runtime-validation.md) 把格式壞掉的預約丟掉，只在主控台留一行。那時欠了一件事：格子看起來是空的，其實有人訂了，只是讀不出來。快取的值不必是後端回應的原樣，可以是**畫面需要知道的全部**：

```ts
export type Day = { rows: Booking[]; unreadable: number };
```

```text
-- 有一筆資料壞掉（疊上 ch10/app 與 ch26/unreadable）
這天有 1 筆預約的資料讀不出來，沒有畫在格子上。看起來空著的時段，訂之前請先問總務。
```

（找總務是替案例編的處理方式。）轉換放在 `queryFn` 裡，所有用到這一天的元件都拿得到同一個數字。如果放在元件裡，忘記顯示的那個就會默默說謊。

### 背景重抓什麼時候會嚇到人

自動更新對「看」很好，對「正在做」可能很糟。審查時找這三種畫面：

- **正在編輯**。表單的初始值來自快取，切去查信再回來，背景重抓把打到一半的內容換掉。進入編輯就複製一份草稿，不跟著快取變。
- **正要點**。清單插入一列，按鈕往下移，點到別人的。排序要穩定，新的不要插在游標附近；危險的操作要再確認一次，並寫出對象。
- **正在念**。報讀軟體的使用者聽到一半，內容被換掉。保住焦點，只播報必要的改變（[Ch 22](./22-accessible-widgets.md)）。

這三點是設計上的建議，本章沒有逐一實測。共同的原則是：**資料可以自動變新，使用者正在操作的東西不行**。

## 動手練習

1. **選 `staleTime`**。替下面的資料各選一個值，並說明重抓由什麼觸發：會議室清單、今天的預約、登入者的姓名、匯率、已經結束的上個月報表。

   <details>
   <summary>參考解答</summary>

   沒有標準數字，要說得出「看到舊的會怎樣」：

   - 會議室清單：10 分鐘以上。一年改不了幾次，看到舊的頂多少一間。`queries.ts` 的 `allRooms` 用這個值。
   - 今天的預約：排程板有即時通知，可以設 30 秒或更長；沒有通知的話要短，因為看到舊的會白跑一趟。
   - 登入者的姓名：`Infinity`，改名之後主動失效。登出時清空整個快取。
   - 匯率：看用途。顯示參考值可以幾分鐘；要拿來成交，就不能用快取的，送出時由後端決定。
   - 上個月的報表：`Infinity`。不會再變的資料，重抓沒有意義。

   </details>

2. **放回來的那一筆，備註不見了**。在「週會」的備註打「帶投影片」，按取消，後端失敗。那一列回來了，備註是空的。為什麼？改到不會弄丟。

   <details>
   <summary>參考解答</summary>

   備註是非受控輸入框裡的字，只存在那個 DOM 元素上。樂觀更新把整列拿掉，元素就被移除；回來的是新建立的一列。`key` 是對的也沒用，它隔著一次「不存在」。

   做法是清單不要拿掉那一列，改成顯示「取消中…」。格子照樣馬上空出來，因為格子用的是扣掉之後的結果。`ch26/keep/src/MyList.tsx`：

   ```tsx
   const { data: bookings = [] } = useQuery(bookingsOn(date), client); // 沒有扣掉正在取消的
   const going = useCanceling();
   ```

   ```text
   ch26/app：備註「」
   練習 2 的解法：備註「帶投影片」
   ```

   推論：樂觀地**移除**東西之前，先問它身上有沒有只存在畫面上的內容。另一個方向是把備註提升成 state，用 id 存，那樣換日期再回來也還在。

   </details>

3. **找出會抓錯的 key**。下面哪些會出事？(a) `["bookings", new Date()]`；(b) `["room", id]`，而 `queryFn` 用了 `id` 和 `locale`；(c) `["search", { q, page }]`；(d) 兩個檔案都用 `["bookings", date]`，一個存陣列，一個存 `{ rows, unreadable }`。

   <details>
   <summary>參考解答</summary>

   - (a) 每次渲染都是新的時間，每次都是新的 key，永遠在讀取。用日期字串。
   - (b) 切換語言後仍顯示舊語言。`locale` 要進 key。
   - (c) 沒問題。TanStack Query 會先把物件的鍵排序再比較，`{ q, page }` 與 `{ page, q }` 相同。本章的迷你版直接用 `JSON.stringify`，這兩個會變成不同的 key。
   - (d) 誰先抓就是誰的形狀，另一個讀到時爆炸。型別檢查抓不到，因為 key 只是一般的陣列。這就是把 key 與 `queryFn` 用 `queryOptions` 綁在一起、只從那裡匯出的原因。

   </details>

## 本章重點整理

- 後端資料在前端永遠是某一刻的副本。它需要的是新鮮期、共用與失效，不是另一個 `useState`。
- 快取用 key 辨認資料；抓取函式用到的變數都要進 key。`staleTime` 管要不要重抓，`gcTime` 管留多久。
- 寫入之後宣告失效，不要逐一通知誰該更新。
- 樂觀更新的猜測和後端的事實分開放。等重抓完成才算結束，失敗前先問後端真相。
- 自動更新不要動到使用者正在操作的東西。

## 自我檢核

- [ ] 能把一個 app 的 state 分成 UI 狀態與伺服器狀態，並說出分法的依據
- [ ] 能解釋為什麼三個元件各自呼叫 `useQuery` 只會送一個請求
- [ ] 看到一個 `useQuery`，能檢查 key 有沒有漏掉變數
- [ ] 能說明「快照回滾」在兩個操作同時進行時會出什麼錯
- [ ] 知道什麼操作**不**該做樂觀更新，並說出替代方式

## 延伸閱讀

- **[Important Defaults](https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults)** — TanStack Query 官方文件
  - **讀哪裡**：全文，很短。上線前逐條決定要不要改
  - **學到什麼**：為什麼它看起來「自己一直重抓」
  - **前提知識**：讀完本章
- **[Optimistic Updates](https://tanstack.com/query/latest/docs/framework/react/guides/optimistic-updates)** — TanStack Query 官方文件
  - **讀哪裡**：「Via the UI」與「Via the cache」兩種，最後的「When to use what」
  - **學到什麼**：本章的「疊一層」是第一種的延伸，「改快取＋快照」是第二種。官方在多處要顯示時建議後者，可以對照本章的理由
  - **前提知識**：看過本章三種寫法的實驗
- **[Concurrent Optimistic Updates in React Query](https://tkdodo.eu/blog/concurrent-optimistic-updates-in-react-query)** — Dominik Dorfmeister，TanStack Query 維護者（2025-04）
  - **讀哪裡**：「Concurrent Optimistic Updates」之後
  - **學到什麼**：寫進快取時，怎麼用 `isMutating` 避免互相覆蓋
  - **前提知識**：上一篇
- **[useOptimistic](https://react.dev/reference/react/useOptimistic)** — React 官方文件
  - **讀哪裡**：狀態怎麼回到真正的值，以及用 reducer 的理由
  - **學到什麼**：為什麼底層資料變了，猜測可以重新套用
  - **前提知識**：[Ch 21](./21-forms.md) 的 Actions

重新整理頁面，日期還是會回到今天（FE-07）。日期不屬於後端，也不只屬於這個分頁：怡君想把「12 月 3 日的排程板」貼給 Kevin。它該住在網址裡。

→ [Ch 27 — 路由：網址也是狀態](./27-routing.md)
