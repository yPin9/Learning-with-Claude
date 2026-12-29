# 練習 E — 排程板的資料層

> **目標**：把 Ch 25–30 學到的東西拼起來，替排程板寫一個資料層：換日期不閃、離開就取消、別人改了看得到、取消可以復原、撞版本時給選擇、斷線有標示。完成後，你能在延遲、斷線、版本衝突與壞資料下說明畫面為什麼不會說謊，也知道檢查器全綠時還有哪些事沒有人確認過。

> **環境**：`lab/practice-e/`、React 19.3.1（檢查用開發版）、TanStack Query 5.108.10、TypeScript 7.1.2、Chromium 161。**沒有在 Chromium 以外的瀏覽器跑過。** 文件與規範的查證日期是 2026-12-29。

## 背景與動機

排程板上線第三週，怡君整天開著它。阿哲收到四則回報，在自己的電腦上一則都無法重現：

- 怡君連按三次「後一天」，標題停在 12 月 5 日，板子卻一直寫著「正在讀」。
- 怡君搭高鐵時取消了一筆預約，畫面上那一筆消失了。到站才發現會議室還佔著。
- 午休時辦公室網路斷過一陣子，板子看起來一切正常，其實停在兩小時前。
- 怡君和同事同時改「客戶簡報」，兩個人都看到「儲存成功」，只有一個人的修改還在。

共通點是：**網路快、只有一個人用的時候都對**。每一章的 lab 都處理過其中一塊，這個練習要你把它們放進同一個程式。難處在交界：取消還沒有結果時，別人的變動觸發了重抓怎麼辦？修改到一半，清單自己更新了，送出時該帶哪個版本？

## 先建立直覺

想像你請了一位特助管會議室。特助有一本筆記、一支電話、一疊便利貼。

```
   你問「週五哪裡空著？」
          │
          ▼
   ┌─────────────┐  筆記有 → 先照筆記回答，同時打電話確認
   │  特助的筆記  │  筆記沒有 → 「我問一下」，不會猜「都空著」
   │ （查詢快取） │  你改口問別天 → 把沒人要的那通電話掛掉
   └──────┬──────┘
          │ 上面貼著便利貼：「怡君說要取消 #1，還沒確認」（樂觀更新）
          ▼
        電話 ───────▶ 行政櫃台（後端）
          ▲  櫃台來電：「有變動」→ 重問一次（即時通知）
          └─ 電話不通 → 主動告訴你「我現在連不上，這是兩點零五分的狀況」
```

規矩有兩條：**筆記只抄櫃台說過的話，猜測寫在便利貼上**；**不知道的時候說不知道**。本練習的大部分錯誤，都是違反其中一條。

類比失準的地方：特助一次只講一通電話，回答不會亂序。瀏覽器同時有好幾個請求，先問的可能最後才答。

## 任務規格

### 開始

```bash
cd web/modern_frontend/lab
node practice-e/new.ts practice-e/my-board      # 建立一份完整、可以直接改的 app
node practice-e/play.ts practice-e/my-board     # 打開它印的網址；在這個終端機打字製造狀況
node practice-e/check.ts practice-e/my-board    # 另一個終端機：跑十個情境
```

`my-` 開頭的目錄不會進版本控制。`play.ts` 接受幾個指令：`drop` 斷線八秒、`edit` 讓另一台電腦改掉「客戶簡報」、`slow` 扣住所有讀取、`go` 恢復正常，其他的它會列出來。

### 起點是什麼

起點是課程的參考修正 `answers/fixed`，再疊三層：

| 疊上去的 | 為什麼 |
|---|---|
| `ch21/app` 的訂房表單 | `answers/fixed` 的表單有兩個缺口：回應弄丟後重送，會說「已經有人訂了」（那個人就是自己）；後端回 503，會說「請檢查內容」 |
| `ch27/app` 的 `useDate.ts` | `answers/fixed` 只檢查日期格式，`2027-02-30` 會通過 |
| `practice-e/starter` 的畫面 | 可以點開來改的預約、復原按鈕、衝突面板、斷線標示。排程板以前沒有修改預約的畫面 |

`practice-e/base.ts` 把前兩列跑給你看（節錄）：

```text
== answers/fixed
回應弄丟，再按一次送出：「16:00–17:00 已經有人訂了，請換時段或會議室。」
後端回 503：「請檢查內容。」
網址寫 2027-02-30：畫面停在 2027-02-30
== ＋ch21＋ch27
回應弄丟，再按一次送出：「訂好了：12月2日週三 16:00–17:00，Seoul「面談」」
後端回 503：「系統沒有接受這筆預約，內容都還在。請聯絡行政，並附上代碼 E-5000。」
網址寫 2027-02-30：畫面停在 2026-12-02
== 後端
直接對 API 訂 2027-02-30：201，存成 2027-02-30
```

最後一行要留意：**後端 `server/rules.ts` 有同一個缺口，這個練習不修它**。前端擋住的是「從網址進來」這一條路，直接呼叫 API 仍然訂得到不存在的日子。真實專案應該修後端，前端的檢查只讓畫面少出錯。

### 你要寫什麼

畫面已經給好，它們只從 `app/src/data.ts` 拿東西。你要重寫這個檔案，介面如下：

```ts
type Day =
  | { status: "loading" }
  | { status: "failed" }                                                     // 從來沒有拿到過
  | { status: "ready"; rows: Booking[]; unreadable: number; old: boolean };  // old：最近一次重抓失敗
type Notice = { booking: Booking } & (
  | { is: "canceled"; text?: string } | { is: "restoring" } | { is: "failed" | "taken"; text: string });
type Saved =
  | { is: "saved" } | { is: "stale"; theirs: Booking }
  | { is: "refused"; error: ApiError } | { is: "unsure" };                   // 沒收到看得懂的回應

useDay(date): Day              useRooms(): Room[]           refresh(): void
useLive(): number | null       // 連著是 null；斷了就回傳從什麼時候開始斷
useCancel(): { notices, cancel(b), undo(b) }
save(base, mine): Promise<Saved>          // base：開始改的時候看到的那一份
rebase(base, mine, theirs): Fields        // 選「用我的修改」時，要送出的內容
```

起點的 `data.ts` 是「晴天版」：能用，但假設一切順利。你可以加檔案，也可以改畫面，**檢查器只看頁面與網路請求，不看你怎麼寫**。改畫面時，下面這些要留著：

| 選擇器 | 內容 |
|---|---|
| `#date[data-date]`、`.block[data-id]`、`#mine li[data-id]`、`.slot` | 標題、板子上的預約、我的預約、可以按的空格 |
| `[aria-busy="true"]` | 正在等第一次的資料 |
| `#board-state`、`#retry` | 讀取中、讀不到、可能過期的說明；再試一次 |
| `#connection` | 斷線時有字，連著時是空的 |
| `#mine-message`、`.undo` | 取消的結果、復原 |
| `#edit`、`#edit-title`／`-start`／`-end`／`-save`／`-message` | 修改的對話框 |
| `#clash`、`#keep-mine`、`#take-theirs` | 衝突面板與兩個選擇 |

### 「不閃」的定義

「不閃」要能檢查，不能靠感覺。每一次畫面更新都要符合這四條：

1. **標題和預約是同一天。** 不能標題換了，格子還是前一天的。
2. **不知道的時候，不能畫成空著。** 沒讀到的日子要標示讀取中，而且沒有可以按的空格。
3. **看過的日子直接出現**，中間不能閃過空白或讀取中。背景可以再更新。
4. **等待只影響等待的那一塊。** 訂房表單要留在原地，打到一半的字也在。

達成的方法不只一種。課程的做法是沒看過的日子顯示佔位、看過的直接換（[Ch 28](./28-suspense-concurrency.md)）。用 `<Suspense>` 也可以。用 Transition 讓標題和格子一起留在舊的一天，等到了再一起換，也符合，條件是等待時有標示。

### 十個情境

| # | 情境 | 必須成立 |
|---|---|---|
| 1 | 快按三次「後一天」，最後問的最先到 | 停在三天後；舊的回應晚到不影響畫面 |
| 2 | 回到看過的日子，後端還沒回應 | 直接出現；離開期間有變動的話，稍後要更新 |
| 3 | 還沒讀到就離開 | 請求被取消，不顯示失敗；再回來時重新問 |
| 4 | 別人改了 | 看得到。重抓途中又有變動也不能漏；一陣密集通知最多重抓 5 次；正在打的字與焦點不動 |
| 5 | 斷線，期間有人訂了一筆，端點先回 503 | 每個分頁 6 秒內都有標示；恢復後標示消失，漏掉的補上 |
| 6 | 連續取消兩筆，第一筆失敗；另外試一次離線時取消 | 馬上消失；重抓不能讓它們跑回來；**只退回失敗的那一筆**，並說是哪一筆 |
| 7 | 取消成功，但回應弄丟，或之後的重抓失敗 | 不說失敗，也不閃回來 |
| 8 | 復原 | 立刻重新訂一筆一樣的（含替誰訂）；連按兩下只有一筆；時段被佔走時說出是幾點 |
| 9 | 改到一半，別人先改了（`E-4120`） | 帶的是開始改時的版本；兩邊的內容並排；照選的做；考慮期間又被改就再問一次 |
| 10 | 一筆看不懂的資料、502、重抓失敗 | 說出來；能再試；手上有舊的就先留著並說可能過期 |

第 8 條「立刻送出取消，復原就是重新訂」是產品決定，後面會討論。

### 不可以

加裝套件；改 `lab/server/`；用 `any` 或 `@ts-ignore` 讓型別閉嘴；用固定的 `setTimeout` 猜「這時候回應應該到了」。

## 期望輸出範例

起點會得到 3/14。每一條失敗都說出要什麼、現在是什麼（節錄）：

```text
失敗  回到看過的日子：同一次更新就換好，背景再更新：後端還沒回應，看過的 12/2 也要直接出現。現在是：標題 12/2，預約 沒有，可以按的空格 0 個，標示讀取中，板子說「正在讀 12月2日週三 的預約…」
失敗  別人改了看得到：不漏最後一次、不洗版、不動正在打的字：41 則幾乎同時到的通知，重抓了 41 次，上限是 5 次
失敗  E-4120：別人先改過，兩邊都給看，照選的做：怡君是看著版本 1 改的，If-Match 應該是 1，送出的是 沒有帶
3/14 通過
```

`#1`、`#2` 是預約的編號。全部完成時，最後一行是 `14/14 通過`。十個情境之外的四項是：型別、全程標題與預約同一天、主控台沒有錯誤、起點沒有被弄壞。

## 如果你卡住了

1. **情境 1 停在「正在讀」**：最後到的回應是 12 月 3 日的。它蓋掉的是什麼？試試「日期 → 內容」一天一格，而不是一個變數。
2. **情境 1 沒有去問 12/5**：你把 `setDate` 包進 Transition 了。按鈕算的是「畫面上的日期加一天」，等待時畫面還是 12 月 2 日，按幾次都得到 12 月 3 日。要嘛別包，要嘛自己記住按到哪一天。
3. **情境 4 漏掉最後一筆**：重抓的那份清單，內容是什麼時候決定的？[Ch 25](./25-async-race-conditions.md) 的口訣是「寫入之前送出的讀取，寫入之後就不能再用」。別人的寫入也算。
4. **情境 5 標示一直沒有消失**：端點回 503 之後，`EventSource` 會永久放棄（[Ch 30](./30-realtime-updates.md)）。
5. **情境 5 第二個分頁沒有標示**：共用連線時，只有負責連線的分頁知道斷了。它有沒有告訴別人？後來才打開的分頁怎麼知道？
6. **情境 6 兩筆一起跑回來**：你在取消前存了整份清單，失敗時整份還原。那份快照裡也有另一筆。
7. **情境 6 離線的那一段等不到**：TanStack Query 預設在離線時**暫停**請求，不是失敗。便利貼一直貼著，沒有人去問櫃台。
8. **情境 9 送出的版本是 2**：你從清單裡拿版本。清單剛剛自己更新了，怡君看的卻是舊的那一份。

## 實作步驟建議

### Step 1：把用戶端接進來

從[練習 B](./practice-b-typed-api-client.md) 的 `solution/client.ts` 開始，它把失敗分成「後端明確拒絕」「沒收到」「看不懂」。那時刻意沒做取消，現在加上 `signal`。

另一個要重新決定的是壞資料。練習 B 的規則是有一筆看不懂就整批 `BAD_RESPONSE`，理由是用戶端不該替畫面做主。現在有畫面了：為了一筆從舊系統匯入的壞資料，整個星期四都不能看，合理嗎？兩種做法檢查器都接受，但不能悄悄少一筆。

這一步先讓用戶端能被取消、能回報看不懂幾筆。情境 3 和 10 要接到畫面才會變綠，那是下一步。

### Step 2：讀取與快取

一天一格。用 TanStack Query 的話，key 裡要有日期，而且 `queryFn` 要把 `signal` 往下傳，否則離開時請求不會停。自己寫也可以，[Ch 26](./26-server-state-cache.md) 的 `ch26/mini/cache.ts` 約 80 行。

三種 `status` 對應三種畫面。寫完先看情境 1、2、10。

### Step 3：即時通知

`ch30/app/src/live.ts` 已經有重連、合併、多分頁共用。它知道斷線，但沒有往外說。替它加一個出口，再想清楚兩件事：

- **什麼時候說**。一秒內就恢復的不值得說。使用者一直看到警告，很快就學會忽略它。
- **說什麼**。「連線中斷」對怡君沒有用，「畫面停在 14:05」才有。

### Step 4：取消與復原

猜測疊在快取上面，不要寫進快取。畫的時候扣掉「正在取消的那幾筆」，失敗時那一筆會自己回來，不必還原任何東西。

然後處理「沒收到回應」。這時你不知道結果，後端知道，所以去問。順序很重要：先重抓完成，再拿掉便利貼，中間才不會閃。

### Step 5：修改與衝突

`base` 是怡君按下預約那一刻看到的內容。版本、「我動了哪些欄位」都從它算，和清單後來怎麼更新無關。

欄位要分組。怡君把結束改成 17:00，別人把開始改成 15:00。各自只送自己改的欄位，會拼出 15:00–17:00，沒有任何人要過這個時段。

### Step 6：整合

跑完整的檢查，再用 `play.ts` 自己按一遍：打 `slow`，連續換日期；打 `lost`，取消一筆。檢查器確認的是規格，不會告訴你按起來順不順。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作（示範，不是唯一的寫法）</summary>

完整檔案在 `lab/practice-e/solution/src/`：`client.ts`、`api.ts`、`live.ts`、`data.ts`。旁邊的 `alt/` 是另一種寫法：沒有查詢函式庫、第一次讀取交給 `<Suspense>`、每個分頁各一條連線、有一筆壞資料就整天當成讀不到。兩份都是 14/14。

**用戶端：清單回報看不懂幾筆**。路由表只改了清單那一行的 `response`，回傳型別就跟著變成 `{ rows, unreadable }`：

```ts
const day = z.array(z.unknown()).transform((all) => {
  const rows = all.flatMap((x) => { const r = booking.safeParse(x); return r.success ? [r.data] : []; });
  return { rows, unreadable: all.length - rows.length };
});
```

**讀取**：

```ts
const client = new QueryClient({
  defaultOptions: {
    // networkMode：預設在離線時「暫停」，畫面會一直停在讀取中，取消會看起來成功。寧可當場失敗、說出來。
    queries: { networkMode: "always", staleTime: 30_000, retry: (times, e) => times < 2 && !(e instanceof Failed && refused(e.failure)), retryDelay: (n) => 300 * 2 ** n },
    mutations: { networkMode: "always" },
  },
});
client.mount();

const limit = (signal: AbortSignal) => AbortSignal.any([signal, AbortSignal.timeout(10_000)]);
const dayOf = (date: string) => queryOptions({ queryKey: ["day", date], queryFn: async ({ signal }) => open(await api("GET /api/bookings", { query: { date }, signal: limit(signal) })) });

/** 每一天都標成過期，畫面上這一天馬上重抓；抓到一半的舊讀取會被取消。 */
export const refresh = (): Promise<void> => client.invalidateQueries({ queryKey: ["day"] });

export function useDay(date: string): Day {
  const { data, isError, isFetching } = useQuery(dayOf(date), client);
  const going = useMutationState({ filters: { mutationKey: CANCEL, status: "pending" }, select: (m) => (m.state.variables as Booking).id }, client); // 只有 useCancel 用這個 key
  if (data) return { status: "ready", rows: data.rows.filter((b) => !going.includes(b.id)), unreadable: data.unreadable, old: isError };
  return { status: isError && !isFetching ? "failed" : "loading" };
}
```

`open()` 把練習 B 的 `Result` 轉成「成功回傳、失敗丟 `Failed`」，因為查詢快取用例外表示失敗。

**即時通知**。`live.ts` 從 Ch 30 改來，頻道上多了三種訊息：

```ts
type Message = "changed" | "up" | "down" | "ask"; // ask：剛打開的分頁問負責的人現在怎麼樣

let known: "up" | "down" | null = null; // 我是負責連線的人時，最後一次說的話
const say = (m: "changed" | "up" | "down") => {
  if (m !== "changed") known = m;
  channel.postMessage(m); // 頻道不會送回給自己，所以自己另外聽一次
  hear(m);
};
const hear = (m: Message) => {
  if (m === "changed") tell();
  else if (m === "ask") { if (known) channel.postMessage(known); }
  else status(m === "up");
};
```

「斷線兩秒才說」放在 `useLive`：

```ts
const stop = subscribe(() => void refresh(), (up) => {
  if (up) { clearTimeout(timer); timer = undefined; setLostAt(null); return; }
  const at = Date.now();
  timer ??= setTimeout(() => setLostAt(at), 2000); // 每次重試失敗都會來，只算第一次
});
```

**取消與復原**：

```ts
/** 直接問後端這一筆還在不在。問不到就是不知道。 */
async function still(b: Booking): Promise<boolean | "unknown"> {
  await refresh();
  const now = await client.fetchQuery(dayOf(b.date)).catch(() => null);
  return now ? now.rows.some((x) => x.id === b.id) : "unknown";
}

// 說明寫在 useMutation 的選項裡，才會每一筆都執行；寫在 mutate() 的第二個參數，只有最後一筆會。
const cancel = useMutation({
  mutationKey: CANCEL,
  mutationFn: async (booking: Booking): Promise<Notice> => {
    const r = await api("DELETE /api/bookings/:id", { params: { id: booking.id } });
    const left = await still(booking); // 重抓完成才算結束，中間不會閃
    if (r.ok || r.error.code === "E-4040" || left === false) {
      // 後端已經說取消了。重抓剛好失敗時，快取裡還有舊的那一筆，要拿掉，不然它會跑回來。
      client.setQueryData(dayOf(booking.date).queryKey, (d) => d && { ...d, rows: d.rows.filter((b) => b.id !== booking.id) });
      return { booking, is: "canceled" };
    }
    return { booking, is: "failed", text: left === true ? "沒有取消成功，請再試一次。" : "連不上伺服器，不確定有沒有取消。連上後請再看一次。" };
  },
  onMutate: (b) => say(b, null),
  onSuccess: (n) => say(n.booking, n),
}, client);

const undo = useMutation({
  mutationFn: async (b: Booking): Promise<Notice | null> => {
    const { room, title, date, start, end, bookedFor } = b, body = { room, title, date, start, end, bookedFor };
    const r = await api("POST /api/bookings", { body, headers: { "idempotency-key": `undo-${b.id}` } }); // 同一筆的復原不管送幾次，只會訂一次
    await refresh();
    if (r.ok) return null;
    if (!refused(r.error)) return { booking: b, is: "canceled", text: "剛才沒有收到回應，不確定有沒有訂回，可以再按一次。" };
    return { booking: b, is: "taken", text: `訂不回來。${explain(r.error, body).text}` };
  },
  onMutate: (b) => say(b, { booking: b, is: "restoring" }),
  onSuccess: (n, b) => say(b, n),
}, client);
```

**修改**：

```ts
// 一起才有意義的欄位綁成一組。只改結束時間，也算決定了整個時段（Ch 25）。
const GROUPS = [["title"], ["room", "date", "start", "end"]] as const;
function touched(base: Fields, mine: Fields): Partial<Fields> {
  const groups = GROUPS.filter((keys) => keys.some((k) => mine[k] !== base[k]));
  return Object.fromEntries(groups.flat().map((k) => [k, mine[k]]));
}
export const rebase = (base: Booking, mine: Fields, theirs: Booking): Fields => ({ ...theirs, ...touched(base, mine) });

export async function save(base: Booking, mine: Fields): Promise<Saved> {
  const body = touched(base, mine);
  if (Object.keys(body).length === 0) return { is: "saved" };
  const r = await api("PATCH /api/bookings/:id", { params: { id: base.id }, body, headers: { "if-match": String(base.version) } });
  void refresh();
  if (r.ok) return { is: "saved" };
  if (!refused(r.error)) return { is: "unsure" };
  if (r.error.code !== "E-4120") return { is: "refused", error: r.error };
  const { current } = r.error;
  // 上次其實改到了，只是回應弄丟：後端現在的內容就是我要的，不必拿自己的修改來問自己。
  const done = Object.entries(body).every(([k, v]) => current[k as keyof Fields] === v);
  return done ? { is: "saved" } : { is: "stale", theirs: current };
}
```

**解答說明**

**沒有任何一處「還原」。** 取消失敗時，把便利貼撕掉，下面本來就是後端說過的內容。取消兩筆、一筆失敗，也不會互相影響。Ch 26 比過四種樂觀更新，這是其中的「疊一層」。

**`still()` 用三種答案。** 還在、不在、不知道。寫成布林值的話，「問不到」一定會被歸到其中一邊，然後畫面就說了謊。

**`networkMode: "always"` 是刻意的。** [官方文件](https://tanstack.com/query/latest/docs/framework/react/guides/network-mode)說預設模式下，沒有網路就不會送出查詢與 mutation，查詢會停在 `paused`。對「離線先記著、連上再送」的產品，這個預設合理。排程板的取消如果無聲地等著，怡君看到的就是「成功」。背景故事裡高鐵那一則就是它。

**通知寫在 `useMutation` 的選項裡。** [官方文件](https://tanstack.com/query/latest/docs/framework/react/guides/mutations)寫明，放在 `mutate()` 第二個參數的回呼，連續呼叫時只執行一次，而且元件要還在。先取消的那筆失敗了，畫面會一個字都沒有。

**`done` 那一行有規格可循。** [RFC 9110 的 If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match) 允許伺服器在「要求的改變看起來已經套用」時直接回 2xx，舉的理由正是先前的回應弄丟了。我們的後端沒有這樣做，由前端比對。同一段也提醒風險：如果別人剛好改成同樣的內容，你會以為是自己改的。會議時段無所謂，扣庫存就不行。

**表單也走新的用戶端。** `api.ts` 把 `Result` 轉回 Ch 21 表單要的例外。收到 503 時，它現在說「不確定有沒有訂到」，比原本的「系統沒有接受」誠實。

</details>

## 值得爭論的三個決定

### 取消要不要等幾秒才送出

另一種復原是「先不送」：按下取消後等五秒，沒有反悔才送 `DELETE`。有些郵件軟體的「復原傳送」就是這樣做的。兩種的代價不同：

| | 立刻送出，復原＝重新訂 | 延後幾秒才送 |
|---|---|---|
| 復原會不會失敗 | 會，時段可能被訂走 | 不會，根本沒有釋出 |
| 等著這個時段的人 | 馬上看得到空出來 | 晚幾秒 |
| 按完就關掉分頁 | 已經取消了 | **沒有取消**，除非另外處理離開的時機 |
| 預約編號 | 換成新的 | 不變 |

這裡選立刻送出，因為第三列的錯誤沒有人會發現：怡君以為取消了，會議室空佔一下午。會改變答案的條件是：編號被別的系統引用（例如門禁或行事曆），或後端提供「取消後保留幾分鐘」的功能。後者最好，但那要改後端，不是前端能自己決定的。

### 壞資料要不要整天擋下

`solution/` 畫出看得懂的，並寫「有 1 筆預約的資料看不懂」。風險是那一筆佔著的時段看起來是空的，怡君訂了才發現（假後端會回 `E-4000`）。`alt/` 整天當成讀不到，安全，但一筆舊資料會讓星期四永久不能用。我選前者，因為少一間會議室可以人工補救。同樣的問題換成病歷過敏紀錄，我會選後者。

### 值不值得多 36 kB

首頁的 JavaScript，gzip 後：

```text
起點 74.1 kB、solution 109.8 kB、alt 75.2 kB
```

`solution/` 多了查詢函式庫，zod 也從報表檔搬到首頁。`alt/` 幾乎沒有變大，代價是大約 150 行要自己維護的程式，裡面有重複請求、取消、過期三種狀態。

整天開著的內部工具，多 36 kB 只付一次，我會選函式庫。公開頁面就要重新算。第一刀可以從 zod 下手：[Ch 35](./35-code-splitting.md) 量過，換成 `zod/mini` 從 22.0 降到 4.6 kB。

## 測試用例

| 操作 | 預期 | 說明 |
|---|---|---|
| 連按三次「後一天」，回應倒著到 | 停在 12/5，整天空著、可以按 | 12/5 沒有預約，「空著」和「還沒讀到」看起來要不同 |
| 看過 12/2、12/3，扣住請求再回到 12/2 | 兩筆預約直接出現 | |
| 在 12/3 時，有人訂了 12/2，再回去 | 稍後出現新的那一筆 | 快取不能永遠相信 |
| 換到 12/3，沒讀到就去 12/4，再回 12/3 | 請求被取消；回來時讀得到 | 把取消當失敗存起來，就再也讀不到 |
| 備註打到一半，別人訂了一筆 | 字和焦點都在 | |
| 清單已經算好還在路上，又有人訂 19:00 | 最後看得到 19:00 | |
| 同時收到 41 則通知 | 重抓不超過 5 次 | |
| 斷線，端點回 503，期間有人訂 | 兩個分頁都標示；恢復後補上 | |
| 取消 #1、#2，#1 回 500 | #1 回來並說明；#2 從頭到尾沒有閃回 | |
| 離線時取消 | 消失、回來、說明 | |
| 取消成功，回應弄丟 | 給「復原」，不說失敗 | |
| 取消成功，之後的重抓都是 503 | 那一筆不回來 | |
| 復原按兩下 | 後端只有一筆，「替淑芬訂」還在 | |
| 取消後時段被阿哲訂走一半，再按復原 | 說出 17:00–17:30 被佔 | |
| 改結束為 17:00，別人改開始為 15:00，選「用我的修改」 | 14:00–17:00 | 拼成 15:00–17:00 就錯了 |
| 同上，考慮時別人又改了主旨 | 再問一次；最後時段是我的、主旨是對方的 | |
| 儲存成功但回應弄丟，再按一次 | 當成成功 | 不該跳出衝突面板 |
| 12/3 有一筆 `start: null` | 說少了 1 筆，或說讀不到 | |
| 網址寫 `?date=2027-02-30` | 停在今天 | |

### 檢查器怎麼避免誤判

競態測試最常見的毛病是靠計時器：「讓甲慢 300 毫秒，乙就會先到」。機器一忙，順序就反了。這裡的後端會**扣住請求**，由腳本決定先放誰：

```ts
b.hold("GET 2026-12-02", "回程");            // 後端已經算好，但回應先不送
await b.book("2026-12-02", "18:00");
await b.take("GET 2026-12-02");              // 等到瀏覽器真的來問了才往下走
const late = await b.book("2026-12-02", "19:00");
b.flush();                                   // 現在才送出那份沒有 19:00 的清單
```

分成去程與回程有必要。扣在去程，後端還沒讀資料，放行時拿到的是最新內容，做不出「過期的清單晚到」。

畫面則是每次 DOM 有變動就記一筆，事後逐筆核對「不閃」的四條。只看最後的樣子，會漏掉閃一下的錯。

我另外開了八個吃滿 CPU 的程序，把兩份解答各跑三次，都是 14/14。還有幾處仍然用時間：等「沒有事情發生」時（例如合併通知之後），以及斷線的 6 秒上限。

### 檢查器自己可靠嗎

```bash
node practice-e/teeth.ts            # 25 種壞法，每種跑指定的情境，約 50 秒
node practice-e/teeth.ts --full     # 每種壞法都跑全部情境，要好幾分鐘
node practice-e/teeth.ts --blind    # 已知抓不到的
```

**該紅的有沒有紅**。每種壞法都指定由哪個情境發現（節錄）：

```text
把換日期包進 Transition，仍用畫面上的日期加一天
  快按三次「後一天」｜按了三次，卻沒有去問 12/5。現在是：標題 12/2，預約 #5 #6，可以按的空格 72 個
If-Match 用清單裡最新的版本
  E-4120｜怡君是看著版本 1 改的，If-Match 應該是 1，送出的是 2
只送改過的欄位，沒有把時段當成一組
  E-4120｜怡君只改了時段，沒動主旨，結果應該是 14:00–17:00「季度簡報」，得到 15:00–17:00「季度簡報」
```

第二個最值得停下來看。帶著 `If-Match`、用最新的版本，聽起來比帶舊的版本更正確，程式碼審查時很容易放行。它的效果是：後端永遠覺得版本對得上，衝突檢查等於關掉，而且沒有任何錯誤。

用 `--full` 看整個矩陣，25 種裡多數只讓一個情境變紅。也就是說，少寫一個情境，就少守住一件事。

**不該紅的有沒有紅**。兩種寫法不同的正確版本要全綠：`alt/`，以及把 `alt/` 換成 Transition、自己記住按到哪一天的版本。後者證明檢查器擋的是「按三次只前進一天」，不是 Transition 本身。

第一次寫 `alt/` 時它有三項變紅，主因是同一個：資料到手之後就沒有再呼叫 `use()`，React 在主控台抗議「上次渲染有呼叫，這次沒有」，畫面也卡在讀取中。那是 `alt/` 的錯，不是檢查器太嚴。

課程的 13 個已知問題也用 `tools/repro.ts` 對 `solution/` 重跑過，沒有一條復發。

**已知的漏洞**。下面四種我故意弄壞過，14 項仍然全綠：

- 重連的間隔沒有隨機。要一千個人同時斷線才看得出來。
- 讀取沒有逾時。後端收了請求卻永遠不回，畫面會一直讀取中。
- 復原沒有帶冪等鍵。按鈕第一下就收起來，擋住了連按；「訂到了但回應弄丟，再按一次」沒有測。
- 看不見的分頁也照樣重抓。

這些則完全沒有測：

| 沒測的事 | 為什麼重要 |
|---|---|
| 連線斷了但瀏覽器不知道 | 筆電睡醒、換 Wi-Fi 時，連線可能看起來還開著。沒有心跳就不會有標示 |
| 閃一下就恢復的斷線 | 規格說不該出聲。要測就得靠計時，會誤判，所以沒放 |
| 負責連線的分頁關掉的空檔 | 換人接手之前，通知可能沒有人收 |
| 板子的高度有沒有跳 | `<Suspense>` 的佔位太矮時，下面的東西會跳上來 |
| Safari、Firefox、手機 | 共用連線用到 Web Locks 與 `BroadcastChannel`，背景分頁的行為也各不相同 |
| 真的報讀軟體 | `#connection` 與 `#board-state` 都是朗讀區域，連續更新時可能很吵 |

## 延伸挑戰（加分）

- **心跳**：讓後端每 15 秒送一則通知，前端超過 40 秒沒收到就當成斷線。先改檢查器，讓它能做出「連線開著但不說話」，看到起點變紅再動手。SSE 的註解行（`:` 開頭）不會觸發事件，前端看得到嗎？
- **補一個洞**：替情境 8 加上「復原成功，但回應弄丟，再按一次」。先讓 `solution/` 通過，再拿掉冪等鍵，確認它會變紅。兩邊都做到才算數。
- **縮小**：把 `solution/client.ts` 換成 `zod/mini`，用 [Ch 35](./35-code-splitting.md) 的 `budget.ts` 訂一個上限。型別和 14 項檢查都要還是綠的。
- **換成補送**：`ch30/replay.ts` 示範過用 `Last-Event-ID` 補送漏掉的變動。把它接上來，比較斷線 1 分鐘與 1 天時，和「重抓一次」各送多少資料。

## 自我檢核

- [ ] `node practice-e/check.ts practice-e/my-board` 顯示 14/14 通過
- [ ] 能用四條可以檢查的規則說明什麼叫「換日期不閃」
- [ ] 能解釋為什麼 `If-Match` 要用開始改時的版本，用最新的版本會發生什麼事
- [ ] 能說出「取消失敗」「沒收到取消的回應」「取消成功但重抓失敗」各自該讓使用者看到什麼
- [ ] 有人提議「離線時先記下來，連上再送」，能說出它適合哪種操作，為什麼不適合這裡的取消
- [ ] 能指出檢查器的三個盲點，並說明其中一個要怎麼補
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

資料層撐住了，不過 Kevin 在計程車上打開連結時，還是要先等程式下載完，才輪得到它開始工作。下一章把第一個畫面搬到伺服器上做。

→ [Ch 31 — SSR、水合與串流](./31-ssr-hydration-streaming.md)
