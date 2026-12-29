# 練習 A — 不用框架的排程板

> **目標**：把 Ch 2–5 學到的東西拼起來，只用 DOM、事件、模組和 `fetch`，做出唯讀版的排程板。完成後你驗證了自己管得住狀態、非同步與畫面更新，也親手量到「整頁重畫」弄丟了哪些東西。

> **環境**：`lab/`、Node 26.11、Chromium 161。這個練習不打包、不裝任何東西，瀏覽器直接載入你的模組。檢查器跑一次約五秒。

## 背景與動機

阿哲接到一個要求：大廳櫃台要放一塊唯讀的排程板，給總機查空檔。它只看不改，要能換日期、搜尋會議室、點選時段。有人說「這麼小的東西，不用框架吧」。

這句話值得認真對待。不用框架的好處是真的：沒有幾十 kB 的下載，沒有版本要跟，放幾年不動也多半還打得開。代價也是真的，但多數人說不清楚代價在哪裡，因為第一次用框架時，那些工作已經被代勞了。

所以你要做兩次。第一次用最直覺的寫法：狀態一變，整頁重畫。它會通過三分之二以上的檢查，然後在打字時露出破綻。第二次把破綻補起來，過程中你會寫出一段程式，它的工作是「比較上次和這次，只改有變的地方」。下一個 Part 會把這段程式一般化。

## 先建立直覺

想像辦公室牆上有一面白板，寫著今天的會議。

- **整頁重畫**：有任何變動，就整面擦掉，照最新的資料重抄一次。內容一定正確，因為永遠是從頭抄的。
- **局部更新**：只擦掉變動的那一格，改寫那一格。很快，但你要自己記得哪些格子受影響，漏掉一格，白板就錯了。

麻煩在於有人正在白板上寫字。整面擦掉時，那個人手上的筆也被抽走了。網頁上「正在寫字的人」是使用者：游標、焦點、打到一半的注音，全部存在 DOM 元素上，元素換了就沒了。

類比失準的地方：白板擦掉重寫要花力氣，瀏覽器重畫一塊小板子其實很快。這個練習的問題出在弄丟東西，速度是次要的。

## 任務規格

### 開始

```bash
cd web/modern_frontend/lab
cp -R practice-a/starter practice-a/my-board
node practice-a/serve.ts practice-a/my-board     # 打開它印出來的網址，改完存檔後重新整理
node practice-a/check.ts practice-a/my-board     # 另一個終端機
```

起點有四個檔案：

| 檔案 | 內容 | 可以改嗎 |
|---|---|---|
| `state.ts` | `State` 型別與初始值 | 不改，檢查器會用這個形狀呼叫你的 `render` |
| `render.ts` | 匯出 `render(state)` | 你寫 |
| `main.ts` | 讀 API、聽事件、更新畫面 | 你寫 |
| `index.html` | 已經連好 v1 的樣式表 | 你寫 |

`serve.ts` 收到 `.ts` 的請求時，把型別剝掉再送出去，和 [Ch 0](./00-environment-setup.md) 看過的 Node 是同一種做法。所以匯入時要寫完整的檔名，例如 `./render.ts`。

### 狀態

畫面上看得到的一切，都要能從這一個物件算出來：

```ts
export type State = {
  date: string; // YYYY-MM-DD
  query: string; // 搜尋框裡的字
  picked: { room: string; start: string } | null; // 選了哪一格
  rooms: Room[];
  bookings: Booking[]; // date 那一天的預約
  status: "loading" | "ready" | "failed";
};
```

> **語法速讀**：`"loading" | "ready" | "failed"` 表示這個欄位只能是三個字串之一，寫錯字時編輯器會畫紅線。`{ … } | null` 是「有這個物件，或什麼都沒有」。

### 畫面要有的元素

檢查器靠這些名字找東西。類別名稱沿用 v1，所以樣式不用自己寫：

| 選擇器 | 內容 |
|---|---|
| `#prev`、`#next` | 前一天、後一天 |
| `#date` | 「12月2日週三」，並帶 `data-date="2026-12-02"` |
| `#query` | 搜尋框，比對會議室名稱，不分大小寫 |
| `#status` | 讀取中、讀不到、沒有符合的會議室；平常是空的 |
| `#retry` | 只在失敗時出現的「再試一次」 |
| `#picked` | 選取的時段，例如「已選 Tokyo 09:30」；沒選就是空的 |
| `.row[data-room]` | 一間會議室一列，第一格是 `.room` |
| `button.slot[data-start]` | 08:00 到 19:30，每列 24 格；選取的那格加上 `on` 與 `aria-pressed="true"` |
| `.block[data-id]` | 一筆預約，用 `grid-column: 起 / 迄` 定位，第 2 欄是 08:00 |

API 有兩個：`GET /api/rooms` 和 `GET /api/bookings?date=2026-12-02`，形狀就是 `shared/domain.ts` 的 `Room` 與 `Booking`。同一個檔案裡的 `addDays`、`toMinutes`、`toTime` 可以直接用。

### 必須做到

1. **狀態只有一份**。其他變數不能偷偷保存「目前是哪一天」。
2. **`render(state)` 是純函式**：不碰 `document`、不改 `state`、同樣的輸入得到同樣的結果。回傳什麼由你決定，一段字串或幾段字串組成的物件都行。
3. **事件委派**：監聽器的數量不能隨會議室或日期增加。
4. **換日期時取消舊請求**。自己取消的請求不能顯示成失敗。
5. **讀取中**不能把前一天的預約留在新日期底下，格子也不能按。
6. **被預約佔住的時段不能選**，前後相鄰的可以（時段是半開區間，15:00–16:00 不佔 16:00）。
7. 換日期後清掉選取，保留搜尋條件。
8. 搜尋框打字、補字、用注音組字都不能中斷。用鍵盤選時段後，焦點留在那一格。
9. 主旨裡的 HTML 只能顯示成文字。

### 不用做

新增與取消預約、即時更新、把日期寫進網址。也不要寫通用的比對演算法，那是 [Ch 13](./13-mini-react-reconciliation.md) 的工作。這裡只比較你自己切好的那幾塊。

## 期望輸出範例

起點跑出來是這樣：

```text
通過  render 是純函式：凍住 state、沒有 document，兩次結果相同
失敗  state 的每個欄位都會影響 render 的結果：改了沒反應：query、picked、status、status、bookings
失敗  第一次打開：三間會議室、兩筆預約：locator.waitFor: Timeout 2000ms exceeded.
失敗  其餘的瀏覽器檢查：還沒跑，先讓上一項通過
1/4 通過
```

第一項是綠的，因為起點的 `render` 只回傳一句話，本來就很純。它不代表你做了什麼。

第一次打開變綠之後，檢查器會展開成 21 項。它用真的瀏覽器、真的鍵盤事件，時區設在洛杉磯，所以日期顯示錯一天會露出來。

全部完成時，最後幾行是：

```text
通過  預約主旨裡的 HTML 只會顯示成文字
通過  後端回 500：說讀不到，按「再試一次」會好
通過  過程中沒有未處理的錯誤
21/21 通過
```

## 如果你卡住了

1. **不知道 `render` 該回傳什麼**：先回傳一整段 HTML 字串，用 `map` 和 `join("")` 把列與格子接起來。之後再決定要不要切開。
2. **按鈕按了沒反應**：把監聽器掛在永遠不會被換掉的 `#app` 上，在處理函式裡用 `event.target.closest(".slot")` 找出按的是哪一格。`closest` 會從被按的元素往上找，找不到回傳 `null`。
3. **取消之後畫面顯示「讀不到」**：`fetch` 被取消時也會丟例外。在 `catch` 裡看 `signal.aborted`，分得出是自己取消的還是真的壞了。
4. **後端回 500，程式卻往下跑**：`fetch` 只有連不上時才丟例外，收到 500 也算成功。要自己檢查 `res.ok`。
5. **主旨裡的 `<` 變成標籤**：放進 HTML 字串之前，把 `&`、`<`、`"` 換成 `&amp;`、`&lt;`、`&quot;`，`&` 要最先換。換成別的順序會發生什麼事？自己試一次。
6. **搜尋框一直失去焦點**：先別急著呼叫 `focus()`。問自己：打一個字之後，搜尋框需要改變什麼？

## 實作步驟建議

### Step 1：先畫出靜態的一天

寫 `render`，用假資料在 Node 裡試，不用開瀏覽器：

```bash
node -e 'import("./practice-a/my-board/render.ts").then((m) => console.log(m.render({ date: "2026-12-02", query: "", picked: null, rooms: [], bookings: [], status: "loading" })))'
```

這就是純函式的好處：不用瀏覽器、不用後端，也能看到結果。

輸出：前兩項變綠。

### Step 2：接上資料與事件，整頁重畫

在 `main.ts` 寫三樣東西：

```ts
let state = initial;

function update(patch: Partial<State>): void {
  state = { ...state, ...patch };
  app.innerHTML = render(state);
}
```

> **語法速讀**：`Partial<State>` 是「`State` 的一部分欄位」，所以可以寫 `update({ query: "to" })`。

`update` 是全程式唯一能改畫面的地方。換日期、搜尋、選取、資料回來，都只呼叫它。接著寫 `load(day)` 抓資料，再掛上 `click` 與 `input` 兩個監聽器。

輸出：16 項變綠，剩下五項紅的。

### Step 3：停下來觀察

先不要修。打開自己的板子，在搜尋框慢慢打 `to`，再切到注音打一個「台」。然後看檢查器怎麼說：

```text
失敗  搜尋：連續打字不中斷，焦點留在搜尋框：「t」焦點在 BODY，列出 taipei,tokyo
失敗  搜尋：在中間補字，游標不會跳走：得到「t」
失敗  搜尋：注音組字到一半不會被打斷：得到「ㄊ」，組字過程 start
失敗  用鍵盤選時段：只有一格標記，焦點留在原處：標記 tokyo 09:30 true；焦點在 BODY；寫著「已選 Tokyo 09:30」
失敗  選時段時，板子上沒有節點被換掉：增減了 242 個元素
```

打了 `t`，`update` 把整頁換掉，搜尋框是新的一個。你原本打字的那個已經不在頁面上，焦點退回 `BODY`，下一個字沒有地方去。注音更糟：組字才開始就被切斷，永遠等不到結束。

資料全部正確，畫面內容也全部正確。壞掉的是**只存在 DOM 元素身上、不在 `state` 裡的東西**：焦點、游標位置、組字狀態、捲動位置。

### Step 4：把會變的切成幾塊

直覺的補救是重畫之後把焦點搶回來。先看它的下場，這是檢查器實際量到的：

```text
整頁重畫，再把焦點搶回來：5 項變紅
  搜尋：連續打字不中斷，焦點留在搜尋框：「ot」焦點在 query，列出
  搜尋：在中間補字，游標不會跳走：得到「kooyt」
  搜尋：注音組字到一半不會被打斷：得到「台ㄊㄞㄊ」，組字過程 start→start
```

打 `to` 得到 `ot`。新的搜尋框拿到焦點，但游標在最前面，第二個字就插在第一個字前面。你可以再補一段存游標位置的程式，接著還有組字、捲動、選取範圍要存，每一種都要記得。

換個方向：打字時，搜尋框本身需要改變什麼？什麼都不用，瀏覽器已經把字放進去了。所以把**不會變的部分**寫在 `index.html`，只替換**會變的部分**：

```
index.html（只寫一次）              每次 update 可能會換
┌ 前一天 [日期] 後一天 ┐            日期的文字
│ 搜尋框                │            （不碰）
├ [狀態列]              ┤            讀取中、讀不到、沒有符合的
│ [板子]                │            幾列會議室
└───────────────────────┘
```

讓 `render` 改成回傳一個物件，一塊一個欄位。`update` 之後，把新的物件和上次那份逐欄比較，不一樣的才寫進 DOM。

輸出：搜尋那三項變綠。

### Step 5：選一格，不該換掉整塊板子

剩下的兩項和選取有關。選了 Tokyo 09:30，板子的 HTML 有一個字不同（多了 `on`），於是整塊被換掉，剛按下去的那顆按鈕也一起消失。

選取要從板子那一塊抽出來，單獨處理：找到舊的那格拿掉標記，找到新的那格加上標記。小心一個交互作用：換日或搜尋會重建板子，標記跟著不見，這時也要重標。

輸出：21/21。

## 從變紅的項目反推原因

`practice-a/teeth.ts` 把參考解答弄壞七種，再加上剛才那種「搶回焦點」。對照自己的結果，通常比盯著程式找得快：

| 寫法 | 變紅的項目 | 檢查器看到什麼 |
|---|---|---|
| 沒有取消舊請求 | 連按兩次、舊請求真的取消了 | 標題是 12 月 4 日，格子裡是 1、2 號預約，那是 12 月 3 日的 |
| 讀取中留著舊預約 | 讀取中 | 日期已經是 12 月 3 日，6 號與 5 號預約還在 |
| 每一格各掛一個監聽器 | 事件委派 | 3 間 87 個，60 間 1455 個 |
| 沒有跳脫主旨 | 主旨裡的 HTML | 畫面上只剩「<」，前面那段變成真的 `<img>` |
| `render` 自己去讀輸入框 | 純函式 | `document is not defined` |
| 不看 `res.ok` | 後端回 500、未處理的錯誤 | `s.bookings.filter is not a function` |
| 用當地時區顯示日期 | 人在洛杉磯 | 「12月1日週二」 |

「不看 `res.ok`」那一列的錯誤訊息出現在 `render` 裡，離真正的原因很遠。500 的回應也是合法的 JSON（一個錯誤物件），程式把它當成預約清單存進 `state`，到了要畫的時候才爆開。看到 `X is not a function`，先往上找這個 `X` 是誰放進來的。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。整頁重畫的第一版在 `lab/practice-a/naive/`，卡在 Step 2 時可以先看那一份。

<details>
<summary>點開參考實作</summary>

檔案在 `lab/practice-a/solution/`，`state.ts` 和起點相同。

`index.html` 的主體，不會變的都在這裡：

```html
<div id="app">
  <header>
    <h1>排程板</h1>
    <div class="days">
      <button type="button" id="prev">前一天</button>
      <strong id="date"></strong>
      <button type="button" id="next">後一天</button>
    </div>
    <label>找會議室 <input id="query" autocomplete="off" /></label>
    <span id="picked"></span>
  </header>
  <p id="status" role="status"></p>
  <section id="board"></section>
</div>
```

`render.ts`：

```ts
// 純函式：state 進，幾段字串出。不碰 document，所以在 Node 裡也能測。
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking, type Room } from "../../shared/domain.ts";
import type { State } from "./state.ts";

/** 畫面切成幾塊，每塊各自更新。picked 不放進 board：選一格不該換掉整塊板子。 */
export type View = { iso: string; date: string; status: string; board: string; picked: State["picked"]; caption: string };

const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => OPEN + i * SLOT);
const HOURS = `<div class="row hours"><span class="room"></span>${SLOTS.map((m) => `<span>${m % 60 ? "" : toTime(m).slice(0, 2)}</span>`).join("")}</div>`;

/** 使用者輸入的文字放進 HTML 之前一定要過這裡。 */
const esc = (s: string): string => s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");

// 沒有時區的日期：用 UTC 解讀，就要用 UTC 顯示（Ch 0 的「日期差一天」）
const dateText = new Intl.DateTimeFormat("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });

export function render(s: State): View {
  const key = s.query.trim().toLowerCase();
  const rooms = s.rooms.filter((r) => r.name.toLowerCase().includes(key));
  const room = s.rooms.find((r) => r.id === s.picked?.room);
  return {
    iso: s.date,
    date: dateText.format(new Date(s.date)),
    status: s.status === "loading" ? "讀取中…"
      : s.status === "failed" ? `讀不到預約 <button type="button" id="retry">再試一次</button>`
      : rooms.length ? "" : "沒有符合的會議室",
    board: HOURS + rooms.map((r) => row(r, s.bookings.filter((b) => b.room === r.id), s.status === "ready")).join(""),
    picked: s.picked,
    caption: s.picked && room ? `已選 ${room.name} ${s.picked.start}` : "",
  };
}

function row(room: Room, bookings: Booking[], ready: boolean): string {
  const slots = SLOTS.map((m) => {
    const taken = bookings.some((b) => m < toMinutes(b.end) && toMinutes(b.start) < m + SLOT);
    const time = toTime(m);
    return `<button type="button" class="slot" data-start="${time}" aria-pressed="false" aria-label="${esc(room.name)} ${time}"${ready && !taken ? "" : " disabled"}></button>`;
  });
  const blocks = bookings.map((b) => {
    const [from, to] = [b.start, b.end].map((t) => (toMinutes(t) - OPEN) / SLOT + 2);
    const who = b.bookedFor ? `<small>（${esc(b.bookedFor)}）</small>` : "";
    return `<div class="block" data-id="${b.id}" style="grid-column: ${from} / ${to}">${esc(b.title)}${who}</div>`;
  });
  return `<div class="row" data-room="${esc(room.id)}"><span class="room">${esc(room.name)}<small>${room.capacity} 人</small></span>${slots.join("")}${blocks.join("")}</div>`;
}
```

`main.ts`：

```ts
// 會動的部分：一個 state、一個 update、一個 paint。其他地方不准改畫面。
import { addDays, type Booking, type Room } from "../../shared/domain.ts";
import { render, type View } from "./render.ts";
import { initial, type State } from "./state.ts";

const $ = (selector: string): HTMLElement => {
  const el = document.querySelector<HTMLElement>(selector);
  if (!el) throw new Error(`index.html 裡沒有 ${selector}`);
  return el;
};
const [date, query, status, board, caption] = [$("#date"), $("#query"), $("#status"), $("#board"), $("#picked")];

// ── 狀態 ───────────────────────────────────────────────────
let state = initial;
let shown: Partial<View> = {}; // 上次畫出去的樣子

function update(patch: Partial<State>): void {
  state = { ...state, ...patch };
  paint(render(state));
}

// ── 畫面：和上次比，不一樣的那塊才動 ─────────────────────────────
function paint(next: View): void {
  if (next.iso !== shown.iso) { date.dataset.date = next.iso; date.textContent = next.date; }
  if (next.status !== shown.status) status.innerHTML = next.status;
  if (next.caption !== shown.caption) caption.textContent = next.caption;
  const rebuilt = next.board !== shown.board;
  if (rebuilt) board.innerHTML = next.board;
  // 板子重建過，標記就跟著不見了，所以兩種情況都要重標。
  if (rebuilt || next.picked !== shown.picked) mark(next.picked);
  shown = next;
}

function mark(picked: State["picked"]): void {
  const old = board.querySelector(".slot.on");
  old?.classList.remove("on");
  old?.setAttribute("aria-pressed", "false");
  if (!picked) return;
  const el = board.querySelector(`[data-room="${CSS.escape(picked.room)}"] [data-start="${picked.start}"]`);
  el?.classList.add("on"); // 被搜尋藏起來的時候找不到，沒關係，state 還記得
  el?.setAttribute("aria-pressed", "true");
}

// ── 資料：同一時間只有一個有效的請求 ──────────────────────────────
let pending = new AbortController();

async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const res = await fetch(path, { signal });
  if (!res.ok) throw new Error(`${path}：${res.status}`); // fetch 遇到 500 不會丟例外
  return (await res.json()) as T; // 只相信、沒檢查；Ch 10 會補上
}

async function load(day: string): Promise<void> {
  pending.abort();
  const { signal } = (pending = new AbortController());
  update({ date: day, picked: null, bookings: [], status: "loading" });
  try {
    const [rooms, bookings] = await Promise.all([
      state.rooms.length ? state.rooms : getJson<Room[]>("/api/rooms", signal),
      getJson<Booking[]>(`/api/bookings?date=${day}`, signal),
    ]);
    update({ rooms, bookings, status: "ready" });
  } catch {
    if (!signal.aborted) update({ status: "failed" }); // 自己取消的，不是失敗
  }
}

// ── 事件：兩個監聽器，和會議室有幾間無關 ───────────────────────────
$("#app").addEventListener("click", (e) => {
  const hit = (e.target as Element).closest<HTMLElement>("#prev, #next, #retry, .slot"); // click 的 target 一定是元素
  if (!hit) return;
  if (hit.id === "prev") load(addDays(state.date, -1));
  else if (hit.id === "next") load(addDays(state.date, 1));
  else if (hit.id === "retry") load(state.date);
  else update({ picked: { room: hit.closest<HTMLElement>(".row")?.dataset.room ?? "", start: hit.dataset.start ?? "" } });
});
query.addEventListener("input", () => update({ query: (query as HTMLInputElement).value }));

load(state.date);
```

**解答說明**

**`render` 和 `paint` 分開。** `render` 決定「該長怎樣」，`paint` 決定「怎麼把現在的畫面變成那樣」。前者可以在 Node 裡測，也容易讀；麻煩全部集中在後者。這個分界之後會一直用到。

**`shown` 存的是上次的描述，不是第二份狀態。** 它只拿來和新的描述比較，任何功能都不從它讀資料。如果有地方寫 `if (shown.iso === …) load(…)`，就是走偏了。

**`next.picked !== shown.picked` 比的是參考。** 這行成立，靠的是 [Ch 4](./04-modern-javascript.md) 的不可變更新：`update` 每次建立新的 `state`，沒改到的欄位沿用同一個物件。如果有人寫 `state.picked.start = "10:00"`，參考沒變，標記就不會動。

**`mark` 在板子重建後也要跑。** 這是局部更新最典型的漏洞：兩塊畫面有相依關係，改了一塊，另一塊要跟著補。把 `rebuilt ||` 拿掉試試看：先選一格，再搜尋，再清空搜尋，標記就不見了，`#picked` 卻還寫著已選。21 項檢查**抓不到這個錯**，延伸挑戰會請你補一項。

**取消之後不再檢查一次 `signal`。** 兩個請求都帶著同一個訊號，被取消時 `await` 一定丟例外，走不到下面的 `update`。如果中間加了別的 `await`，例如先等一段動畫，就要在 `update` 之前補上檢查。

**`as T` 沒有證明任何事。** `getJson` 直接相信後端。在這塊唯讀的板子上，壞資料最多讓畫面停在「讀不到」；要認真處理，等 [Ch 10](./10-runtime-validation.md)。

</details>

## 你付了多少，又換到什麼

`practice-a/count.ts` 數了每個動作新增與移除的元素。板子全部只有 121 個元素：

```text
整頁重畫：畫面共 121 個元素｜搜尋框打一個 t 215｜選 Tokyo 09:30 242｜換到後一天 478
局部更新：畫面共 121 個元素｜搜尋框打一個 t 193｜選 Tokyo 09:30 0｜換到後一天 434
```

選時段從 242 降到 0，是這次重寫的成果。

另外兩個動作幾乎沒有改善。打一個 `t`，結果只是 Seoul 那一列不見，Taipei 和 Tokyo 一個字都沒變，卻也被丟掉重建，因為「板子」是我們切出來的最小單位，裡面動了一處就整塊換。

想再省，就要把每一列也變成獨立的一塊：這列還在不在？是不是搬了位置？多出來的插在哪裡？每問一題就多一段程式，而且每一段都只適用於「會議室的列」。預約清單、下拉選單各要再寫一次。

現在把你寫的對應列出來：

| 狀態變了 | 要改的地方 | 誰記得這件事 |
|---|---|---|
| `date` | 日期文字、`data-date`、板子、標記 | 你 |
| `query` | 板子、標記、狀態列 | 你 |
| `picked` | 兩格的標記、`#picked` | 你 |
| `bookings` | 板子、標記 | 你 |
| `status` | 狀態列、格子能不能按 | 你 |

五個狀態就有十幾條對應。再加一個功能，例如「只看有視訊設備的會議室」，這張表每一列都要重新檢查一次。

React 接手的就是最右邊那一欄。你只寫 `render`，由它比較前後兩份描述、找出要改的地方，不用事先切塊。代價是多下載一個函式庫，並且要遵守它的規則，例如告訴它「這一列和上一次的哪一列是同一個」。

所以開頭那句「這麼小的東西，不用框架吧」有答案了：看那張表會不會長大。櫃台那一塊可能永遠就這五列，不用框架很合理。怡君整天在用的那一塊，每個月都會多一列。

## 測試用例

| 操作 | 預期 | 說明 |
|---|---|---|
| 第一次打開 | 三列；5、6 號預約 | |
| 按「後一天」 | 12 月 3 日；1、2 號預約 | |
| 後端慢 400 毫秒，按「後一天」 | 立刻換日期、清空預約、寫「讀取中」、格子不能按 | 不能掛著前一天的預約 |
| 12 月 3 日特別慢，連按兩次 | 停在 12 月 4 日；3、4 號預約 | 沒取消會變成 1、2 號 |
| 搜尋框打 `to` | 剩 Tokyo；焦點還在搜尋框 | |
| 打 `tyo`，回到第一個字後面補 `ok` | `tokyo` | 搶回焦點的寫法會得到 `kooyt` |
| 用注音打「台」 | 「台」，組字一次完成 | |
| 搜尋 `to` 之後換日 | 搜尋條件還在，仍只有 Tokyo | 搜尋字要存在 `state` |
| 搜尋 `zzz` | 沒有列，狀態寫「沒有符合的會議室」 | 空白畫面會被當成壞掉 |
| 用 Enter 選 Tokyo 09:30 | 只有一格標記，焦點不動 | |
| Tokyo 14:30、15:00、15:30、16:00 | 可、不可、不可、可 | 半開區間 |
| 主旨是 `<img src=x onerror=…>` | 原樣顯示成文字 | |
| 後端回 500，再按「再試一次」 | 先寫「讀不到」，再恢復正常 | |

### 檢查器自己可靠嗎

全綠也可能是檢查器太鬆，所以 `teeth.ts` 要求每一種壞法都要變紅，任何一種沒被抓到就回報失敗：

```text
8 種壞法都抓得到
```

它也有抓不到的東西。前面提過「重建後忘記重標」就會漏網；「狀態只有一份」也沒有檢查，只能靠讀程式。檢查器全綠時，能說的是「這 21 件事成立」。

## 延伸挑戰（加分）

- **替檢查器補一個洞**：在 `practice-a/check.ts` 加一項：選 Tokyo 09:30 → 搜尋 `tai` → 清空 → 標記還在。先確認參考解答會通過，再把 `rebuilt ||` 拿掉，確認它會變紅。兩邊都做到才算數。
- **捲動位置**：把視窗縮到 600 像素寬，將板子捲到下午，再選一格。整頁重畫版和局部更新版各會怎樣？
- **輪到即時更新**：每 10 秒重抓一次目前這一天。資料沒變時，畫面應該一個元素都不動；有人剛好在選時段時，焦點不能跳走。你的 `paint` 做得到嗎？差在哪一步？
- **每一列各自更新**：讓打一個 `t` 只移除 Seoul 那一列，用 `count.ts` 確認數字下降。只為會議室的列寫，不用通用。寫完後保留它，讀完 Ch 13 再回來比較。

## 自我檢核

- [ ] `node practice-a/check.ts practice-a/my-board` 顯示 21/21 通過
- [ ] 能說出四樣只存在 DOM 元素上、不在 `state` 裡的東西，以及整頁重畫為什麼會弄丟它們
- [ ] 能解釋重畫後呼叫 `focus()` 為什麼會把 `to` 打成 `ot`
- [ ] 能指出自己的程式裡，哪些畫面更新彼此相依，漏掉一個會怎樣
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自的取捨
- [ ] 有人問「這個頁面需要框架嗎」，能用「狀態對畫面的對應表會不會長大」來回答

你剛才靠 `Partial<State>` 和 `| null` 得到不少提醒，也用 `as T` 關掉了一個。下一個 Part 把這套型別系統從頭講清楚：它在比對什麼，什麼時候會放你過去。

→ [Ch 6 — 結構化型別與推論：TypeScript 比對的是形狀](./06-structural-typing.md)
