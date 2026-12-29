# Ch 39 — 記憶化與 React Compiler

> **目標**：能判斷一處記憶化有沒有擋到東西、為什麼沒擋到；會讀 React Compiler 的輸出，查出它跳過哪些元件，並決定自己的專案要不要開。

> **環境**：`lab/ch39/`、React 19.3.1、babel-plugin-react-compiler 1.0.0、@vitejs/plugin-react 6.4.0、Vite 8.4.6。次數在同一版本上每次相同；毫秒數量測時，機器上同時有很多別的工作，只能看大概。重跑本章的次數：`bash ch39/run.sh`，約 50 秒；時間另外跑 `node ch39/cost.ts`。來源查證日 2026-12-29。

## 為什麼需要這個？

[上一章](./38-performance-profiling.md)留下一則 React 自己給的建議：換一天時，近三百個 `Block` 收到內容相同的新陣列，請考慮記憶化。

照做很快，`Block` 外面包一層 `memo` 就好。包完量一次（`ch39/memo`，60 間會議室）：

```text
現況：……換一天 2／120／340／587
現況，Block 加 memo：……換一天 2／120／340／587
```

四個數字是 `Board`、`Row`、`Slot`、`Block` 各執行幾次。最後一個還是 587，一次都沒少。

那換成號稱會自動處理的 React Compiler 呢？**也是 587**。

這兩次失敗的原因不同，修好它需要同時知道兩邊。這一章先弄清楚記憶化靠什麼運作，再看編譯器替你做到哪裡、停在哪裡。

## 先建立直覺

翻譯社替老客戶留底稿。同一份合約再送來，翻過的就直接把上次的譯本給你，省下幾小時。

為了快，櫃台不逐字比對，**只看封面的文件編號**。這帶來兩種出錯的方式：

- 客戶把同一份合約重印一次，編號換新。內容一字不差，櫃台還是重翻。留底稿白留了。
- 客戶拿原本那份塗改了幾行，編號沒變。櫃台把舊譯本還給你，**內容是錯的**。

第一種浪費錢，第二種出事。React 比較 props 用的 `Object.is` 就是看編號：是不是同一個物件，不管裡面寫什麼。

失準的地方：翻譯社會留很多份底稿，React 的每個位置只留最近一次。A 換成 B 再換回 A，要重算兩次。

## 記憶化在省什麼、花什麼

三個工具記的東西不同：

| 工具 | 記住什麼 | 沒變時省下什麼 |
|---|---|---|
| `memo(元件)` | 上次的 props 與渲染結果 | 整個元件函式，以及它底下的子樹 |
| `useMemo(計算, 依賴)` | 計算的結果 | 那段計算；**以及**讓下游收到同一個物件 |
| `useCallback(函式, 依賴)` | 函式本身 | 函式照樣每次建立，省的是下游的比較結果 |

後兩個常常是為了第一個而存在：`memo` 要有效，傳給它的物件和函式都得是同一個。單獨一個 `useCallback`，下游沒有人在比較，就什麼都沒省到。

代價也有三種。每次渲染要比較依賴；上次的值一直留在記憶體；最貴的一種是**人要維護依賴**，加一個 prop 就可能讓整條鏈默默失效，而畫面完全正常，沒有人會發現。

所以本課一路的預設是不寫，量到問題再加。

### 為什麼失效了也不知道

`ch39/src/Fail.tsx` 有一個會重跑的父元件，底下的孩子全都包了 `memo`，只差在收到什麼：

```tsx
const options = { unit: "分" };
const cached = useMemo(() => list.map((x) => x * 2), [options]);
// …
<Child id="數字與字串" value={3} />
<Child id="物件字面值" value={{ unit: "分" }} />
<Child id="箭頭函式" onPick={() => {}} />
<Child id="children"><b>粗體</b></Child>
<Child id="useMemo 依賴新物件" value={cached} />
```

父元件重跑 10 次，看每個孩子跑幾次（`node ch39/fail.ts`）：

| 孩子收到的東西 | 只有手寫的 `memo` | 加上編譯器 |
|---|---|---|
| 數字與字串 | 0 | 0 |
| `useCallback` 包過的函式 | 0 | 0 |
| 物件字面值 | 10 | 0 |
| 箭頭函式 | 10 | 0 |
| `children` 裡有元素 | 10 | 0 |
| `useMemo`，但依賴是新物件 | 10 | 0 |
| 自己讀了一個會變的 context | 10 | **10** |

中間四種是同一個原因：重印的合約，編號是新的。`children` 最容易漏看，因為 JSX 的外觀不像在傳物件。[Ch 12](./12-mini-react-elements.md) 說過，`<b>粗體</b>` 就是一個物件字面值。

最後一列是另一回事。[Ch 18](./18-context-external-store.md) 講過，context 的更新會跳過中間、直接送到讀的人手上。`memo` 只管 props，擋不住它。編譯器也擋不住。

## React Compiler 做了什麼

它是一個建置工具，讀你的元件，改寫成會自己記住中間結果的版本。原始碼不變，瀏覽器收到的是改寫後的。

```tsx
export function Mine({ me, bookings }: { me: string; bookings: Booking[] }) {
  const mine = bookings.filter((b) => b.owner === me);
  return <section><h2>我的預約</h2><Count n={mine.length} /></section>;
}
```

`node ch39/compile.ts` 印出編譯後的樣子（中文註解是我們加的）：

```tsx
export function Mine(t0) {
  const $ = _c(8);                             // 這個元件實例的 8 格快取
  const { me, bookings } = t0;
  let t1;
  if ($[0] !== bookings || $[1] !== me) {      // 依賴有變才重算
    let t2;
    if ($[3] !== me) { t2 = b => b.owner === me; $[3] = me; $[4] = t2; }
    else { t2 = $[4]; }
    t1 = bookings.filter(t2);
    $[0] = bookings; $[1] = me; $[2] = t1;
  } else {
    t1 = $[2];                                 // 沒變，拿上次的
  }
  const mine = t1;
  let t2;
  if ($[5] === Symbol.for("react.memo_cache_sentinel")) {  // 第一次渲染
    t2 = <h2>我的預約</h2>; $[5] = t2;         // 之後永遠是同一個元素
  } else { t2 = $[5]; }
  let t3;
  if ($[6] !== mine.length) {                  // 只看長度，不看整個陣列
    t3 = <section>{t2}<Count n={mine.length} /></section>;
    $[6] = mine.length; $[7] = t3;
  } else { t3 = $[7]; }
  return t3;
}
```

（為了好讀，合併了幾行換行。）

有三處值得停下來看。

**依賴是它找的。** 沒有陣列要維護，也就不會漏寫。加一個 prop，重新建置就跟著更新。

**它比人切得細。** 人會寫 `[mine]`，它發現畫面只用到 `mine.length`，就只比長度。別人改了一筆標題，`mine` 是新陣列、長度沒變，最後那段 JSX 不會重建。

**它記住的是元素。** 回傳同一個元素物件時，React 會略過那棵子樹，這是 [Ch 15](./15-render-and-commit.md) 的規則。所以就算 `Count` 沒有包 `memo`，效果也像包了一樣。`Mine` 自己則照樣執行：編譯器省的是函式**裡面**的工作，以及往下的連鎖反應。

`_c` 來自 `react/compiler-runtime`，背後是一個 hook，快取存在這個元件實例身上。元件卸載，快取就沒了，兩個實例也不共用。

### 接到 Vite

`@vitejs/plugin-react` 6 起，做法是多接一個 Babel：

```ts
import babel from "@rolldown/plugin-babel";
import react, { reactCompilerPreset } from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react(), babel({ presets: [reactCompilerPreset()] })],
});
```

本課的寫法在 `ch39/compiler.ts`，是同一件事包成函式。怎麼確認真的有作用？打包後的程式裡會出現 `react/compiler-runtime` 的程式碼；官方文件也說 React DevTools 會在元件旁邊標出徽章（這一點本課沒有實測）。

## 套到排程板上

`node ch39/runs.ts` 對每一版各跑「不用」和「用」。先看 v1：

```text
v1：打一個字 2／120／2880／604，換選一格 1／60／1440／302，換一天 2／120／2880／587；gzip 91.8 kB
　＋編譯器：打一個字 2／60／1440／604，換選一格 1／0／1440／302，換一天 2／60／2880／587；gzip 93.8 kB
```

打一個字，格子從 2880 降到 1440，然後停住。把兩輪分開看就清楚了。

v1 打字會渲染兩輪：第一輪 `query` 變了，第二輪是 effect 把篩選結果存進另一份 state（FE-02）。

- **第一輪**，篩選結果還沒更新，`Board` 把上次的 `Row` 元素原封不動交回去，60 列全部略過。可是 1440 格照跑：每一格都讀了那個裝著 `query` 的大 context。
- **第二輪**，結果更新了，60 列要跑。列裡面的格子 props 沒變，元素是快取的，全部略過。

編譯器省下的是第二輪的格子和第一輪的列。剩下的 1440 次，原因是「`Slot` 訂閱了整包資料」。多跑的那一輪則是「有一個多餘的 effect」。這兩件事都寫在你的程式裡，而且都是合法的寫法。**編譯器保證行為不變，所以它不會改變誰訂閱了什麼，也不會刪掉你的 effect。**

### 先修好前面的問題，再套一次

| 版本 | 打一個字 | 換選一格 | 加上編譯器：打字 | 加上編譯器：換選 |
|---|---|---|---|---|
| 疊上 Ch 15 到 17 | 1／60／1440／302 | 1／60／1440／302 | 1／60／1440／302 | 1／60／1440／302 |
| 再疊 `ch18/app` | 1／0／0／0 | 1／2／2／9 | 1／0／0／0 | 1／2／2／9 |
| `ch18/app` 拿掉手寫的 `memo` | 1／60／1440／302 | 1／60／1440／302 | 1／60／**0／0** | 1／60／**48**／9 |

第二列：Ch 18 拆好 context、只往下傳原始值之後，編譯器沒有東西可以再省。

第三列把 Ch 18 的兩個 `memo` 拿掉，交給編譯器。架構是對的，它就能發揮：打字時 1440 格變 0。但和手寫版還是有兩處不同。

- **60 列都跑了**，不是 0。`Board` 重新篩選後得到新陣列，於是重新建立 60 個 `Row` 元素。編譯器不會替元件加上「比較 props」這一關，它只在元素沒變時略過。
- **換選一格跑了 48 格**，不是 2 格。被選的那一列要重建自己的格子，一列 24 格是同一段快取，要嘛全用舊的，要嘛全部重建。兩列就是 48。

48 次函式呼叫不痛不癢。但它說明了一件事：官方文件說啟用編譯器後可以安心移除 `memo`，指的是結果正確，次數不保證一樣。

### 為什麼第一列一點都沒省

這是最讓人意外的一列。`v1` 換選一格時編譯器能讓 60 列都不跑，修過前三章的版本反而一列都沒少。

差別在 [Ch 16](./16-where-state-lives.md) 改的這個函式：

```ts
/** 篩選結果算得出來，所以不存。名字保留 use 開頭，呼叫的地方不用改。 */
export function useVisibleRooms(rooms: Room[], query: string): Room[] {
  const wanted = query.trim().toLowerCase();
  return rooms.filter((r) => r.name.toLowerCase().includes(wanted));
}
```

它已經不呼叫任何 hook 了，只是名字還像。編譯器靠名字判斷：`use` 開頭的一律當成 hook，**每次渲染都必須呼叫**，不能放進 `if` 裡略過。於是每次都得到一個新陣列，下游跟著全部重建。而這個函式本身又沒有 hook 也沒有 JSX，編譯器也沒有去改寫它。

`ch39/named` 只做一件事：改名成 `visibleRooms`。

```text
前三章，改名：……換選一格 1／60／1440／302
　＋編譯器：……換選一格 1／0／1440／302
```

60 變 0。名字在 React 裡帶著意義：**沒有呼叫 hook 的函式，不要取 `use` 開頭**。這條規則在沒有編譯器的年代只是整潔，現在會影響效能。

### 回到開頭那 587 次

現在兩次失敗都解釋得了。`Block` 長這樣：

```tsx
function Block({ name, cell, stop, onOpen }: …) {
  const { me } = useData();   // 只為了知道這筆是不是我訂的
```

換日期時，日期先變，新的預約還沒回來，這時會先用舊資料渲染一輪。`useData()` 的 context 裡有 `date`，所以 302 個 `Block` 全部被叫醒，`memo` 和編譯器都攔不住。等新資料來了再跑 285 次，合計 587。

先拿掉這個訂閱。`Row` 本來就讀了同一個 context，由它算好 `mine` 傳下去（`ch39/mine`）：

```text
現況，Block 不讀 context：……換一天 2／120／340／587
　＋編譯器：……換一天 2／120／340／285
```

只改結構，仍是 587：`Row` 還是會重跑，每次切出新的 `cell`。再加上編譯器，`Row` 發現 `bookings` 是同一個，直接交回上次的結果。那一輪白工消失了，剩下的 285 次是真的有新內容。

**先讓該知道的人才知道，再談記住。** 順序反過來，兩種工具都沒有施力點。

## 它跳過了誰

編譯器遇到沒把握的函式，會原樣放過，不影響其他函式。這很安全，也很安靜：建置照樣成功，不會有任何訊息。

`ch39/report.ts` 接上它的 `logger`，把紀錄印出來。先看為此準備的樣本：

```bash
node ch39/report.ts ch39/rules.tsx
```

| 函式 | 寫法 | 編譯器 | lint（`npx oxlint`） |
|---|---|---|---|
| `Fine` | 普通的篩選 | 編譯 | 沒問題 |
| `ReadsRef` | 渲染時讀 `ref.current` | 跳過：Cannot access refs during render | 報錯 |
| `HookInIf` | `if` 裡呼叫 hook | 跳過：Hooks must always be called in a consistent order… | 報錯 |
| `Silenced` | 用 `eslint-disable` 關掉 effect 依賴檢查 | 跳過：one or more React ESLint rules were disabled | 沒說話 |
| `Finally` | `try…finally` | 跳過：Handle TryStatement without a catch clause | 沒說話 |
| `OptedOut` | 寫了 `"use no memo"` | 跳過 | 沒說話 |
| `useToday` | 名字像 hook，沒有呼叫 hook | 沒有回報 | 沒說話 |
| `Clock` | 渲染時呼叫 `new Date()` | **編譯** | 報錯 |
| `SortsProps` | `bookings.sort(…)`，就地改了 props | **編譯** | 沒說話 |

跳過的原因分成三類。前兩個是**違反規則**，該改的是程式。`Silenced` 是**關掉檢查的後果**：既然依賴檢查被停用，編譯器就不相信這個元件。`Finally` 則是**它還沒學會**，程式沒有錯。

兩份名單互相漏掉對方抓得到的，所以兩個都要看。

> **語法速讀**：`"use no memo"` 是一個指示詞，寫在函式第一行，像 `"use strict"` 那樣是一個單獨的字串。它請編譯器不要動這個函式。反過來的 `"use memo"` 則是指名要編譯。

### 真的專案裡的兩個

拿排程板現況來查，跳過 1 個，另有 1 個沒有回報：

```text
編譯 21 個，跳過 1 個，沒有回報 1 個
  跳過  BookingForm（BookingForm.tsx）：Support value blocks (conditional, logical, optional chaining, etc) within a try/catch statement
  沒有回報  useVisibleRooms（useVisibleRooms.ts）
```

`BookingForm` 在 `try` 裡用了 `?.` 和 `??`，1.0.0 還不支援。這是正常的程式，全頁也只有一個表單，不值得為了編譯器改寫。

再疊上前一章的虛擬清單 `ch38/window`，會多一個：

```text
  跳過  Board（Board.tsx）：Cannot access refs during render
```

`Board` 沒有在渲染時讀 ref。問題在它怎麼拿 hook 的回傳值：

```tsx
const list = useWindow({ … });           // 回傳 { box, items, after }，box 是一個 ref
<div ref={list.box} …>{list.items.map(…)}</div>
```

一個物件裡混著 ref 和一般資料，編譯器分不出 `list.items` 是不是在讀 ref。改成解構就通過了：

```tsx
const { box, items, after } = useWindow({ … });
```

兩種寫法執行起來完全一樣。最重的元件被跳過，而你毫不知情，這就是為什麼要把名單印出來看。

## Rules of React：編譯器相信的事

編譯器敢把結果存起來，前提是你的元件守規矩。官方把規矩整理成 Rules of React，重點有三組：

1. **元件與 hook 是純的**：同樣的輸入得到同樣的輸出；副作用放在渲染外面；props、state、hook 的引數與回傳值，以及已經交給 JSX 的值，都不可以改。
2. **由 React 呼叫元件和 hook**：不要自己寫 `Row(props)`，也不要把 hook 當成值傳來傳去。
3. **hook 的規則**：只在最上層、只在元件或 hook 裡呼叫。

以前違反第一組，多半沒事：下次渲染重新算一遍，錯誤就被蓋掉。有了快取，就會留下來。

### 編譯成功、lint 通過，畫面是錯的

`ch39/src/Stale.tsx` 把篩選條件放在一個自己會變的物件裡：

```tsx
class RoomFilter {
  #query = "";
  #rooms = ["Taipei", "Tokyo", "Seoul"];
  type(text: string): void { this.#query = text; }
  rows(): string[] { return this.#rooms.filter((r) => r.toLowerCase().includes(this.#query)); }
}
export function Stale() {
  const [filter] = useState(() => new RoomFilter());
  const [, redraw] = useState(0);
  // onChange：filter.type(文字); redraw((n) => n + 1);
  return <p id="rows">{filter.rows().join("、")}</p>;   // 節錄
}
```

在輸入框打 `tai`：

```text
  不用編譯器：Taipei
  用編譯器　：Taipei、Tokyo、Seoul
編譯器對它的紀錄：Stale 編譯；lint 找到 0 個問題
```

這就是塗改了合約、編號卻沒換。`filter` 從頭到尾是同一個物件，編譯器比較過，認定結果不必重算。

`redraw((n) => n + 1)` 這種「強迫重畫」是警訊：它存在的理由，正是 React 看不到真正的改變。

自己寫的類別還能改，套件就麻煩了。官方的 lint 規則 `incompatible-library` 列出兩個已知的例子：react-hook-form 的 `watch()` 與 TanStack Table 的 `useReactTable()`，編譯器遇到名單上的會自動跳過。MobX 的 `observer` 也有問題，但文件說還偵測不到，建議用 `"use no memo"`。（本課沒有裝這些套件，未實測。）

所以開編譯器之前，問的第一個問題是：**哪些套件給我的是「自己會變的物件」？** 第二個是：**測試有沒有驗證畫面會更新？**

## 帳單

| 項目 | 不用 | 用 |
|---|---|---|
| 首頁 JavaScript（gzip） | 94.9 kB | 97.5 kB |
| 打包時間，4 次中位數（範圍） | 173 ms（153–223） | 752 ms（652–986） |
| 開頁後的記憶體（堆積） | 4.3 MB | 4.5 MB |
| 換一天的渲染時間，放慢四倍，8 次 | 75 ms（64–89） | 72 ms（63–76） |

（`node ch39/cost.ts`，對象是疊到 Ch 22 的現況。記憶體只讀一次，差 0.1 到 0.4 MB 都出現過。）

打包時間的差距在重跑時有 3.7 倍到 7 倍，因為要多跑一次 Babel。這個專案只有二十個檔案，等的時間還不到一秒；檔案上千時才會是問題。

渲染時間的兩個範圍幾乎重疊，**看不出差別**。這和次數一致：現況的三個動作，用不用編譯器，執行次數一個都沒變。

官方公告提到 Meta Quest Store 的初次載入與換頁最多改善 12%，某些互動快了 2.5 倍以上，同時註明各家結果會不同。它有沒有用，看你的程式裡還剩多少「props 沒變卻重跑」。

### 所以排程板要不要開

**我們的判斷：現在不開。** 三個動作一次都沒省到，要多付 2.6 kB，還多一個建置環節。`ch39/mine` 也沒有併進主線，它省下的 302 次很輕，時間上的差距落在雜訊裡。

什麼會推翻它：打算加入不熟悉 `memo` 規則的新成員；或開始出現「加了 prop，某處 `memo` 失效」的問題。那時編譯器的價值在於**防止退步**，不必靠每個人記得。

新專案的答案不一樣。官方建議新程式直接使用，本課也同意：沒有舊的違規要處理，成本最低的時候就是一開始。

## 漸進採用

舊專案不要一次全開。順序是：

1. **先開 lint，不開編譯器**。修掉它找到的違規，這一步本身就在除錯。
2. **印出跳過的名單**，看重要的元件在不在上面。
3. **挑一個目錄開**，跑完測試、上線觀察，再擴大。

第三步有兩種做法。用過濾條件指定檔案（`ch39/compiler.ts` 的 `compilerFor`），或開 annotation 模式，只編譯寫了 `"use memo"` 的函式：

```text
v1 帶著快取的函式：全部編譯 13 個，只列 Board、Row、Slot 三個檔 4 個，annotation 模式 0 個，不用 0 個
```

annotation 模式是 0，因為沒有人寫標記。設定了卻忘記標，和沒裝一樣，也不會有人提醒。

（`report.ts` 說 v1 編譯了 15 個，這裡只有 13 個帶著快取。`useBoard` 和 `useDate` 裡沒有值得存的東西，編譯後和原本相同。）

舊的 `memo`、`useMemo` 怎麼辦？官方建議先留著，因為拿掉它們會改變編譯結果；要刪就搭配測試。前面的 60 列和 48 格就是例子。

**版本要鎖死。** 官方說如果測試覆蓋不足，就用精確版本 `1.0.0`，不要寫 `^1.0.0`：之後的小版本可能改變記憶化的方式，剛好踩到你的違規。

## Babel 版與 Rust 版

以下是 2026-12-29 查到的現況，這一塊變動很快：

- 本章用的 `babel-plugin-react-compiler`，npm 上最新的穩定版仍是 1.0.0。
- React 團隊把編譯器改寫成 Rust，開發已移到獨立的 `react/compiler` 倉庫，建在 Oxc 這套工具上。主倉庫裡有一個還沒合併的提案，要移除舊的 Rust 移植；同一系列的計畫最後會移除 JavaScript 版。
- 用法是 `react({ compiler: true })`，另外要裝 `oxc-transform-react`。**本課的環境沒有裝，未實測。**
- 成熟度的說法不一致：Oxc 的文件說可以用在正式環境，`@vitejs/plugin-react` 6.4.0 的說明仍標示為實驗性。
- 速度方面，Oxc 自己的初步測試說比 Babel 快十倍以上，並拿一百多個倉庫比對過輸出。這是作者自測的數字。

react.dev 的安裝頁還沒有提到 Rust 版。今天要開，用 Babel 版；之後換過去，預期要改的是建置設定，元件不必動（推測，本課沒有試過）。換的那天，把 `report.ts` 這類名單前後各印一次比對。

## 何時還要手寫

有了編譯器，大部分的 `useMemo` 和 `useCallback` 不必寫。留下來的有三種：

- **值是 effect 的依賴**，而你需要明確控制它何時改變。官方把手寫的定位成這種逃生口。
- **編譯器跳過的元件**，又確實量到問題。
- **需要「比較 props」這一關**：大量相同的列，父元件常常重建它們，像上面的 60 列。

反過來，手寫不該用來保證正確。官方文件說 `memo` 是效能最佳化，不是保證，React 仍可能重新渲染。**拿掉所有記憶化之後程式會壞，那個錯誤原本就在**，只是被蓋住了。

## 踩雷集錦

1. **把計數器寫在元件裡，量出漂亮的假數字**：我們第一版在 `Row` 裡呼叫 `probe("Row")`，編譯後它被放進 `if` 裡，數到的是「快取沒中幾次」，把 60 次報成 0 次。計數要在編譯之後才加，或看 DevTools。
2. **以為裝了就全都有**：被跳過的元件沒有任何提示。把跳過名單印出來，放進審查。
3. **為了通過檢查寫 `eslint-disable`**：在編譯器眼中，等於宣告整個元件不可信。實測 `eslint-disable-next-line react-hooks/exhaustive-deps` 會讓它跳過；`oxlint-disable-next-line react/exhaustive-deps` 不會，編譯照常進行，漏寫的依賴就留在裡面。
4. **開編譯器的同一次提交刪掉所有 `memo`**：出問題時分不清是哪一個造成的。分兩次做。
5. **`useMemo` 的依賴裡有每次新建的物件**：完全無效，還多花比較的成本。oxlint 的 `exhaustive-deps` 會指出來。
6. **用 `panicThreshold: "all_errors"` 追求全部編譯**：實測連 `try…finally` 這種合法、只是還沒支援的寫法，也會讓建置失敗。正式建置維持預設的 `none`。

## 進階：再往深一層

### 為什麼它不直接幫每個元件加 `memo`

`memo` 的比較是一整個元件對一整組 props，一個變了就全部重做。編譯器在函式裡面切出很多小段，每段有自己的依賴，`Row` 的標題和格子可以分開失效。它還能做到人做不到的事：手寫的 `useMemo` 是 hook，不能放在提早 `return` 的後面，編譯器的快取格是固定編號，放在哪裡都行。

代價就是上面看到的：父元件真的重建了元素，它不會再攔一次。

### 快取太多會怎樣

每一格都要比較、要占記憶體。值每次都變的地方，快取只是額外的工作，例如每次按鍵都不同的輸入框。編譯器會略過明顯不值得的部分，像 `on ? "slot on" : "slot"` 這種算一次比記一次還便宜的字串，就沒有放進快取。帳單上的 2.6 kB 就是這些 `if` 和 `else` 的重量，讀起來重複，所以壓縮後不多。

### 和訂閱式的框架比

[Ch 45](./45-choosing-a-framework.md) 會談另一條路：資料變了，只通知用到它的那一行。React 的選擇是照樣從上往下重跑，再盡量略過沒變的。編譯器讓「略過」變得便宜，模型沒有換。所以「誰擁有這份狀態、誰讀它」的設計，在 React 裡仍然是第一順位。

## 審查別人的程式要看哪裡

- 新增的 `useMemo`／`useCallback`：下游有人在比較嗎？執行次數從多少變多少？
- 新增的 `memo`：每一個 prop 都是原始值或穩定的物件嗎？元件裡有沒有讀常變的 context？
- `use` 開頭的函式：真的有呼叫 hook 嗎？
- `eslint-disable`、`"use no memo"`：旁邊有沒有寫原因和移除條件？
- `redraw`、`forceUpdate`、`setTick`：在掩飾哪個自己會變的物件？
- 升級編譯器版本：跳過名單的差異有沒有附上？

## 動手練習

1. **修好 `Stale`**。不准用 `"use no memo"`。改完跑 `node ch39/fail.ts`，哪一項檢查會變紅，為什麼那代表成功？

   <details>
   <summary>參考解答</summary>

   讓 React 看得到改變：把篩選字串放進 state，清單在渲染時計算。

   ```tsx
   const ROOMS = ["Taipei", "Tokyo", "Seoul"];
   export function Stale() {
     const [query, setQuery] = useState("");
     return (
       <div>
         <input id="filter" onChange={(e) => setQuery(e.target.value)} />
         <p id="rows">{ROOMS.filter((r) => r.toLowerCase().includes(query)).join("、")}</p>
       </div>
     );
   }
   ```

   兩種建置都顯示 `Taipei`。「編譯後停在舊畫面」那一項會失敗，因為它預期有問題。`redraw` 也一起消失了。

   </details>

2. **不用編譯器，把 587 降到 285**。從 `ch39/mine/src/Row.tsx` 開始。需要加哪兩樣東西？少一樣會怎樣？

   <details>
   <summary>參考解答</summary>

   ```tsx
   const cells = useMemo(() => toCells(bookings.filter((b) => b.room === room.id)), [bookings, room.id]);
   // …
   const Block = memo(function Block({ name, cell, mine, stop, onOpen }: …) { … });
   ```

   少了 `useMemo`，每個 `cell` 都是新物件，`memo` 比較後認為全部變了。少了 `memo`，`cell` 穩定了，卻沒有人拿它來比較。加上「不讀 context」，一共三個條件，缺一個，換一天就是 587（三種都實測過）。

   實測除了換一天變成 285，換選一格的 `Block` 還從 18 降到 0，比編譯器更好。原因同 48 格那段：那一列要重建，編譯器會連帶重建裡面的 `Block`；`memo` 則會逐個比較。

   代價是三個條件得靠人維持。有人在 `Block` 多傳一個 `style={{…}}`，它就默默失效。

   </details>

3. **審查一份提案**。說明是：「啟用 React Compiler，並移除全部 41 處 `useMemo`、`useCallback`、`memo`。建置通過、測試全綠，效能應該更好。」你會要求什麼？

   <details>
   <summary>參考解答</summary>

   一、拆成兩份，先開編譯器，保留手寫的。二、附上跳過名單，最重的幾個元件在不在裡面。被跳過的元件又拿掉手寫的記憶化，會比原本更慢。三、「應該更好」要換成次數：挑三個動作，前後各執行幾次。四、列出回傳「自己會變的物件」的套件，並指出哪個測試會驗證畫面跟著更新。五、版本是否鎖定、怎麼關掉。

   測試全綠要追問一句：測試跑的是編譯後的程式嗎？很多專案的測試設定和建置設定是分開的。

   </details>

## 本章重點整理

- 記憶化比的是「是不是同一個」。每次新建就白費，偷偷改內容就出錯。
- `memo` 擋 props，擋不住 context。要先減少誰訂閱了什麼。
- React Compiler 自動找依賴、切得比人細，但保證行為不變，所以不會改你的 context 切法和 effect。
- v1 的格子停在 1440；修好結構後，編譯器才有東西可以省。
- 跳過是安靜的。名單要自己印，lint 和編譯器各有漏掉的。
- 沒有呼叫 hook 的函式不要取 `use` 開頭。
- 排程板現況不開，次數沒有差別；新專案建議一開始就開。

## 自我檢核

- [ ] 能說出 `memo` 失效的四種常見寫法，以及它們共同的原因
- [ ] 能讀懂編譯後的 `if ($[0] !== …)`，指出一段 JSX 的依賴是什麼
- [ ] 能解釋為什麼編譯器把 v1 的 2880 降到 1440 就停住
- [ ] 能說出怎麼查出一個元件有沒有被編譯、為什麼被跳過
- [ ] 能舉一個「編譯成功、lint 通過，畫面卻是舊的」的例子
- [ ] 能替自己的專案決定開或不開，並說出什麼情況會改變決定

## 延伸閱讀

- **[React Compiler: Introduction](https://react.dev/learn/react-compiler/introduction)** — React 官方文件
  - **讀哪裡**：What does React Compiler do? 與 What should I do about useMemo, useCallback, and React.memo?
  - **學到什麼**：它處理的兩種情況，以及官方對新舊程式的不同建議
  - **前提知識**：本章的編譯前後對照
- **[Rules of React](https://react.dev/reference/rules)** — React 官方文件
  - **讀哪裡**：Components and Hooks must be pure 那一組的每一條，都有錯與對的例子
  - **學到什麼**：編譯器相信你會遵守的事
  - **前提知識**：Ch 15 的渲染與提交
- **[incompatible-library](https://react.dev/reference/eslint-plugin-react-hooks/lints/incompatible-library)** — React 官方文件
  - **讀哪裡**：全文，很短
  - **學到什麼**：哪些套件會給你「自己會變的物件」，以及替代寫法
  - **前提知識**：本章的 `Stale` 例子
- **[React Compiler v1.0](https://react.dev/blog/2025/10/07/react-compiler-1)** — React 部落格，2025-10-07
  - **讀哪裡**：鎖定版本與舊有記憶化的段落
  - **學到什麼**：為什麼小版本升級也可能改變行為；Meta 的數字與它的但書
  - **前提知識**：本章的漸進採用
- **[React Compiler support in Oxc](https://oxc.rs/blog/2026-08-18-react-compiler-support)** — Oxc 部落格，2026-08-18
  - **讀哪裡**：效能與相容性測試的段落
  - **學到什麼**：Rust 版怎麼驗證輸出和 Babel 版一致；數字是作者自測的
  - **前提知識**：本章的 Babel 版與 Rust 版一節

網路順暢時，排程板已經夠快。網路一斷，重新整理就什麼都沒有。下一章處理這件事。

→ [Ch 40 — 離線與 PWA](./40-offline-pwa.md)
