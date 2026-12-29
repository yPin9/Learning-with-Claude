# Ch 14 — 迷你 React（三）：hooks 與可中斷的渲染

> **目標**：能解釋 hook 為什麼要照順序呼叫、更新為什麼排進佇列，並說清楚「可以中斷的渲染」解決什麼、解決不了什麼。

> **環境**：`lab/ch14/`、React 與 react-dom 19.3.1、scheduler 0.28.0、Chromium 161。毫秒與列數每次會有出入，看量級。

## 為什麼需要這個？

上一章的迷你版還欠兩件事。

第一，**狀態沒有家**。搜尋字串放在模組變數，改完要自己呼叫 `draw()`。畫面上如果有兩個一樣的搜尋框，它們會共用同一個變數。元件是函式，執行完區域變數就消失，它需要一個在兩次執行之間還在的地方放東西。

第二，**渲染不能停**。`build` 一路遞迴到底，三百列、每列一毫秒，主執行緒就佔住三百毫秒，按什麼都沒反應。[Ch 3](./03-event-loop.md) 說過，解法是把工作切開、中間讓出。可是遞迴做到一半的進度存在呼叫堆疊裡，JavaScript 沒辦法把堆疊收起來、晚點再打開。

這兩件事看起來無關，答案卻在同一個地方：**渲染器要替每個元件保留一筆自己的紀錄**。紀錄可以放狀態，也可以記住「做到哪裡了」。React 把這筆紀錄叫 **fiber**。

## 先建立直覺

**hook 像一排沒有標籤的藥盒**。醫生說「每天照順序打開」，第一格胃藥、第二格血壓藥。格子上沒有寫名字，靠的是每天順序都一樣。哪天心血來潮跳過第一格，手就會伸進錯的格子，而且盒子不會提醒你。

**可中斷的渲染像打草稿**。牆上貼的是正本，桌上打的是草稿。電話響了可以先去接，草稿沒寫完不影響任何人看牆上那張。寫到一半內容改了，揉掉重寫也沒關係。寫完，一次換上去。

```
牆上（畫面）  第 1 版 ─────────────────────────────▶ 第 2 版
                                                    ↑ 一次換上
桌上（草稿）  [做 5 ms][讓出][做 5 ms][讓出] … [做完]
                       ↑ 點擊在這裡被處理
```

類比失準的地方：藥盒是一個人用一盒，元件則是**畫面上每出現一次就有一盒**。同一個 `Counter` 寫兩次，就有兩盒，互不相干。

## 核心：hook 是照順序的陣列

fiber 上多了一個欄位 `hooks`，是一個陣列。所有 hook 都從同一個函式拿格子（`ch14/mini/react.ts`）：

```ts
let current: { fiber: Fiber; root: Root; cursor: number } | null = null;

function callComponent(fiber: Fiber, type: Component, root: Root): Child {
  current = { fiber, root, cursor: 0 };
  try { return type(fiber.props); } finally { current = null; }
}

function slot(first: () => unknown): Hook {
  if (!current) throw new Error("hook 只能在元件執行時呼叫");
  const old = current.fiber.old?.hooks[current.cursor++];
  const hook: Hook = old ? { ...old } : { state: first(), queue: [] };
  current.fiber.hooks.push(hook);
  return hook;
}
```

呼叫元件之前，把「現在輪到誰」放進模組變數，游標歸零。元件裡每呼叫一次 hook，游標加一。`useState()` 沒有傳任何名字，它能知道自己是誰，靠的就是這兩件事：**現在是哪個元件在執行，以及這是第幾次呼叫**。

這也解釋了為什麼在事件處理函式裡呼叫 hook 會出錯：那時沒有元件在執行，`current` 是 `null`。

### `useState`：格子加佇列

```ts
export function useState<T>(initial: T | (() => T)): [T, (next: Update<T>) => void] {
  const hook = slot(() => (typeof initial === "function" ? (initial as () => T)() : initial));
  for (const next of hook.queue) hook.state = typeof next === "function" ? next(hook.state) : next;
  const { root } = current!, { queue } = hook;
  hook.set ??= (next) => { queue.push(next); schedule(root); };
  return [hook.state as T, hook.set as (next: Update<T>) => void];
}
```

`set` 做兩件事：把更新放進佇列，通知渲染器。它**沒有改 state**。新的 state 是下次渲染時，從舊值開始，把佇列裡的更新照順序套用一遍得到的。

為什麼不直接改？因為渲染可能做到一半被丟掉。直接改的話，丟掉草稿時還得把 state 改回去。佇列讓「舊值」和「要做的更新」分開存，重來幾次結果都一樣，等提交成功才清空。

`hook.set ??=` 讓同一格永遠回傳同一個函式。React 也這樣保證，所以把 `setDate` 寫進依賴陣列不會造成重跑。`useRef` 更簡單，就是格子裡放一個 `{ current }` 物件，從來不更新，直接改它的內容，所以不會觸發渲染。

### 三次更新，為什麼只加一

`ch14/src/steps.tsx` 有兩顆按鈕：

```tsx
onClick={() => { setN(n + 1); setN(n + 1); setN(n + 1); }}              // 值 ×3
onClick={() => { setN((x) => x + 1); setN((x) => x + 1); setN((x) => x + 1); }}  // 函式 ×3
```

```bash
node ch14/hooks.ts
```

```text
值 ×3
  迷你版      畫面 1；渲染 1、渲染 1、渲染 1
  真的 React  畫面 1；渲染 1
歸零：畫面 0；渲染 0
函式 ×3
  迷你版      畫面 3；渲染 1、渲染 2、渲染 3
  真的 React  畫面 3；渲染 3
```

第一顆裡呼叫了三次，畫面只到 1。`n` 是一個普通的常數，這次渲染時它是 0，按鈕的處理函式抓住的就是這個 0（[Ch 4](./04-modern-javascript.md) 的閉包）。三次都是「設成 1」。迷你版甚至在第一次 `setN` 之後就已經重新渲染過，也沒有用：處理函式手上還是舊的 `n`。

第二顆傳的是函式，意思是「拿到當時的值，再加一」，三個函式依序套用，得到 3。**新值要從舊值算出來時，用函式**。

兩邊畫面相同，渲染次數不同。迷你版每次 `set` 都立刻渲染，React 會等處理函式跑完，把三次更新合成一次渲染，叫**批次更新**。補上這個能力是[練習 C](./practice-c-extend-mini-react.md) 的其中一題。

## 弄壞它：把 hook 放進 if

```tsx
const [proxy, setProxy] = useState(true);
let bookedFor = "";
if (proxy) [bookedFor] = useState("Kevin");   // 只有替別人訂的時候才需要
const [room] = useState("Tokyo");
const [title] = useState("客戶簡報");
```

按「改成自己訂」，`proxy` 變成 `false`，第二個 hook 不呼叫了：

```text
迷你版，替別人訂時：會議室 Tokyo、主旨 客戶簡報、替 Kevin
迷你版，改成自己訂：會議室 Kevin、主旨 Tokyo，沒有任何錯誤
真的 React，替別人訂時：會議室 Tokyo、主旨 客戶簡報、替 Kevin
真的 React，改成自己訂：（整頁空白）
  Rendered fewer hooks than expected. This may be caused by an accidental early return statement.
```

```
        第 0 格   第 1 格    第 2 格    第 3 格
存的    true      Kevin     Tokyo     客戶簡報
這次    proxy     room      title     （沒人拿）
                  ↑ 拿到 Kevin
```

會議室變成了 Kevin。迷你版安靜地給出錯的資料，如果這是一張訂單，它就送出去了。React 會數格子，數量不對就丟例外，寧可整頁空白也不要用錯的資料繼續。

所以規則是：**hook 要寫在元件的最上層，不能放在 `if`、迴圈、提早 `return` 之後**。要的是條件式的「結果」，不是條件式的「呼叫」：永遠呼叫 `useState("Kevin")`，再用 `proxy` 決定要不要顯示。

不必靠肉眼找。`npx oxlint` 的 `react/rules-of-hooks` 規則會直接指出這一行：「React Hook "useState" is called conditionally」。

### 為什麼不乾脆給名字

`useState("bookedFor", "Kevin")` 不就沒有順序問題了？React 團隊考慮過，[Dan Abramov 的文章](https://overreacted.io/why-do-hooks-rely-on-call-order/)逐一說明為什麼不行。最關鍵的是組合：把 `useState` 包成自己的 hook 之後，兩個自訂 hook 可能剛好用了同一個名字，同一個自訂 hook 也可能在一個元件裡用兩次。用順序就沒有撞名的問題，每次呼叫自然有自己的一格。

`ch14/src/app.tsx` 就有例子，`useJson` 用了兩次，分別抓會議室和預約，內部各有一個 `useState` 和 `useEffect`，共四格，互不干擾：

```tsx
const rooms = useJson<Room[]>("/api/rooms", []);
const bookings = useJson<Booking[]>(`/api/bookings?date=${date}`, []);
```

代價是這條要靠工具守住的規則。

## `useEffect`：登記，提交後才執行

渲染期間不能連線、不能發請求，因為草稿可能作廢。要和外部打交道的事先登記，等畫面真的換上去再做：

```ts
export function useEffect(run: () => unknown, deps?: readonly unknown[]): void {
  const hook = slot(() => null), before = hook.effect?.deps;
  const same = before && deps?.every((d, i) => Object.is(d, before[i]));
  hook.effect = { run, deps, due: !same, cleanup: hook.effect?.cleanup };
}
```

函式裡沒有執行 `run`。它比較兩次的依賴陣列，決定這次要不要做，然後就結束。提交之後，渲染器走一遍新的樹，先執行所有該做的清理，再執行所有該做的 effect。

外層與內層各登記兩個 effect，一個依賴日期，一個沒有依賴陣列：

```text
第一次：連線 內層 12/2、每次都跑 內層、連線 外層 12/2、每次都跑 外層
重畫：每次都跑 內層、每次都跑 外層
換一天：斷線 內層 12/2、斷線 外層 12/2、連線 內層 12/3、每次都跑 內層、連線 外層 12/3、每次都跑 外層
關掉：斷線 外層 12/3、斷線 內層 12/3
```

這四行迷你版和真的 React 完全相同。值得注意的有三點：

- **「重畫」時沒有重新連線**。日期沒變，依賴相同，這個 effect 跳過。
- **「換一天」先斷完所有舊的，再連新的**。清理函式印出 `12/2`，它是上一次渲染建立的閉包，記得的是舊日期，剛好就是該斷的那一條。
- **「關掉」時全部清理**。元件離開畫面，沒有清理函式的訂閱就會留著，這正是 FE-09，[Ch 17](./17-effects.md) 會修。

## 底層機制：把遞迴改成可以停的迴圈

### 三個指標，隨時知道下一個是誰

上一章的 `Instance` 用陣列存子節點，走訪靠遞迴。現在改成三個指標：

```
           App
          ↓ child  ↖ parent
        header ──sibling──▶ main
        ↓                   ↓
        h1 ──▶ input        Board
```

> 對照原始碼：我們的 `parent`、`old`、`gone`，在 React 的 `FiberNode` 裡叫 `return`、`alternate`、`deletions`；`child` 與 `sibling` 同名。

「做完這個，下一個是誰」變成一個不需要記憶的問題：

```ts
function step(fiber: Fiber, root: Root): Fiber | null {
  if (typeof fiber.type === "function") reconcile(fiber, callComponent(fiber, fiber.type, root));
  else if (fiber.type !== TEXT) reconcile(fiber, fiber.props.children);
  if (fiber.child) return fiber.child;
  let at: Fiber | null = fiber;
  while (at && !at.sibling) at = at.parent;
  return at?.sibling ?? null;
}
```

有孩子就往下，沒有就往右，再沒有就往上找到有右邊兄弟的祖先。走訪順序和遞迴完全一樣，差別是進度不再藏在呼叫堆疊裡，全部寫在**一個變數**：下一個 fiber。想停就停，記住它，下次接著做。

React 核心成員的[設計筆記](https://github.com/acdlite/react-fiber-architecture)說，fiber 是「重新實作的呼叫堆疊，專門給元件用」，一個 fiber 就是一個虛擬的堆疊框。

### 工作迴圈

```ts
function schedule(root: Root): void {
  if (current) throw new Error("渲染途中不能更新 state");
  root.draft = root.next = makeFiber(…, root.tree);   // 蓋到一半的舊草稿直接丟掉
  if (!root.running) work(root);
}

function work(root: Root): void {
  root.running = true;
  const deadline = performance.now() + root.slice;    // 預設 5 毫秒
  try {
    do {
      root.next = step(root.next!, root);
      if (!root.next) commitRoot(root);
    } while (root.next && performance.now() < deadline);
  } catch (error) { root.next = null; throw error; }
  finally { root.running = false; }
  if (root.next && !root.waiting) {
    root.waiting = true;
    later(() => { root.waiting = false; if (root.next) work(root); });
  }
}
```

（`makeFiber` 的參數有省略。）

做滿 5 毫秒就停下來，用 `MessageChannel` 排一個新任務繼續，中間瀏覽器可以處理點擊、更新畫面。這兩個選擇和 [Ch 3](./03-event-loop.md) 看過的 React 排程器相同。React 的迴圈在 `workLoopConcurrentByScheduler`，條件是 `null !== workInProgress && !shouldYield()`，形狀一樣。

`do…while` 而非 `while` 是刻意的：每一輪至少做一個節點。否則機器很慢時，可能每次一進來就到期，永遠沒有進度。

### 兩棵樹，一次換上

渲染期間同時有兩棵樹：`root.tree` 是畫面上的，`root.draft` 是草稿。草稿的每個 fiber 用 `old` 指回畫面上對應的那個，拿它的 DOM 和 hook 來用，但不修改它。

提交時才真的改 DOM，最後一行 `root.tree = draft`，草稿轉正。這種做法叫**雙緩衝**，遊戲繪圖也用同樣的方法避免畫面撕裂。提交**不能中斷**，不然使用者就會看到換了一半的畫面。

迷你版每次都建立全新的 fiber。React 為了少產生垃圾，只留兩份輪流用，原始碼的 `createWorkInProgress` 會先看 `alternate` 有沒有可以回收的。

## 量測：點擊要等多久

`ch14/src/heavy.tsx` 有 300 列，每列故意算 1 毫秒。按下「全部重算」，約 60 毫秒後真的用滑鼠點另一顆按鈕：

```bash
node ch14/latency.ts
```

```text
迷你版，一口氣做完
  點擊在做到第 300 列時處理，畫面首列「第 2 版」、末列「第 2 版」
  途中 0 個畫面，全部 371 ms
迷你版，每 5 毫秒讓出
  點擊在做到第 60 列時處理，畫面首列「第 1 版」、末列「第 1 版」
  途中 19 個畫面，全部 321 ms
真的 React，點擊裡直接 setState
  點擊在做到第 300 列時處理，畫面首列「第 2 版」、末列「第 2 版」
  途中 0 個畫面，全部 349 ms
真的 React，計時器裡 setState
  點擊在做到第 300 列時處理，畫面首列「第 2 版」、末列「第 2 版」
  途中 1 個畫面，全部 306 ms
真的 React，包在 startTransition 裡
  點擊在做到第 60 列時處理，畫面首列「第 1 版」、末列「第 1 版」
  途中 19 個畫面，全部 312 ms
```

**讓出之後，點擊幾乎馬上處理，總時間沒有變短**。三百列還是要算三百毫秒，只是不再擋路。並行不會讓工作變少。

**做到第 60 列時，首列和末列都是「第 1 版」**。已經算好的 60 列還在草稿上，使用者看不到一半新、一半舊的畫面。

**真的 React 預設不讓出**。這最容易誤會：「React 18 之後渲染都可以中斷」不正確。點擊裡和計時器裡的更新都一口氣做完，要包進 `startTransition`，明說「這個不急」，才會分段。原始碼的判斷在 `performWorkOnRoot`：更新屬於較急的那幾級（`lanes & 127` 不是 0），或等太久過期了，就走不讓出的 `renderRootSync`。

理由是，讓出有代價：畫面要晚一點才換。使用者按了按鈕，通常寧可一次等完。分得出急與不急的，只有寫程式的人。

## 少了優先順序會怎樣

迷你版只有一種更新，規則是「有新的更新，舊草稿就丟掉重來」。做到一半時再更新一次：

```text
做到一半再更新一次：
  迷你版，一口氣做完：Row 執行 600 次，提交 2 次
  迷你版，每 5 毫秒讓出：Row 執行 400 次，提交 1 次
  真的 React，startTransition：Row 執行 600 次，提交 2 次
每隔 100 毫秒更新一次，共 10 次，這段期間：
  迷你版，每 5 毫秒讓出：提交 0 次
  真的 React，startTransition：提交 3 次
```

第一組裡，迷你版看起來很聰明：前一份草稿做了 100 列就作廢，直接算最新的，總共省了 200 列。

第二組就露出問題了。算一次要 300 毫秒，每 100 毫秒就來一個新的更新，草稿永遠打不完，**十次更新期間畫面完全沒動**。使用者看到的是當掉的頁面，雖然按鈕都還有反應。這叫**飢餓**（starvation）。

React 用三樣東西處理：

- **優先順序**。每個更新帶著一個等級，內部叫 **lane**。急的可以打斷不急的，同樣不急的則各自渲染（19.3 起的行為）。上面的實驗裡，第二個 Transition 沒有打斷第一個，所以畫面持續有進展。提交幾次和機器快慢有關，重點是不為零。
- **跳過**。急的先渲染時，不急的更新留在佇列裡，下一輪再算。這是佇列要記下每個更新的原因之一。
- **過期**。等太久的更新會升級，改成一口氣做完，不再讓出。原始碼的 `computeExpirationTime` 給 Transition 的期限是 5 秒。

哪些更新該標成不急、畫面上怎麼告訴使用者「還在更新」，是 [Ch 28](./28-suspense-concurrency.md) 的主題。

## 對比與取捨

三章下來，迷你版有 246 行；`react-dom-client.development.js` 有三萬一千多行。差在哪裡：

| 項目 | 迷你版 | 真的 React | 哪裡會再談 |
|---|---|---|---|
| 批次更新 | 每次 `set` 都渲染 | 處理函式跑完才渲染一次 | 練習 C、Ch 15 |
| 更新範圍 | 永遠從根開始，全部重跑 | 沒有更新、props 也沒換的子樹會跳過 | Ch 15、18 |
| 同一個值再設一次 | 照樣渲染 | 多半會略過 | Ch 15 |
| 優先順序 | 沒有，新的一律打斷舊的 | lanes，並有過期機制 | Ch 28 |
| effect 的時機 | 提交後立刻執行 | 看更新的來源，可能在繪製之後 | Ch 15 |
| 事件 | 每個元素各掛一個 | 根節點統一監聽，再分派 | Ch 12 |
| 元件丟出例外 | 停在上一份畫面，例外往外丟 | 移除整棵樹，或交給錯誤邊界 | Ch 29 |
| 沒有的功能 | context、memo、`ref` 屬性、Suspense、水合 | 都有 | 練習 C、Ch 28、31 |

更新範圍那一列對效能影響最大：排程板打一個字，迷你版會把每個格子的函式都跑一遍。

## 踩雷集錦

1. **在提早 `return` 後面呼叫 hook**：`if (!room) return null;` 寫在 `useEffect` 前面，和放在 `if` 裡一樣，格數會變。把 hook 全部移到最上面，條件放進 effect 裡或 JSX 裡。
2. **在渲染途中更新 state**：`if (x) setY(1)` 寫在元件本體。迷你版直接丟例外；React 允許更新自己，會立刻重跑一次，條件寫錯就會一直重跑，直到它丟出「Too many re-renders」。多數時候代表 `y` 是算得出來的值，不需要存（[Ch 16](./16-where-state-lives.md)）。
3. **在渲染裡做副作用**：上面的實驗裡，400 次 `Row` 只換來一次提交，前 100 次的結果被丟掉。渲染裡如果寫了「送出紀錄」，就會多送 100 筆。審查時檢查元件本體：除了計算和呼叫 hook，還做了別的事嗎？
4. **`useState(expensive())`**：括號裡的函式每次渲染都會執行，只是結果被忽略。要傳函式本身：`useState(expensive)` 或 `useState(() => expensive(x))`。看 `slot` 的程式就知道，只有開新格子時才會呼叫它。
5. **把函式存進 state**：`setHandler(fn)` 會被當成「從舊值算新值」，`fn` 被拿去呼叫，存進去的是它的回傳值。要寫成 `setHandler(() => fn)`。
6. **頁面上有兩份 React**：元件用 A 份的 `useState`，渲染器屬於 B 份，兩份的「現在輪到誰」是不同的變數，於是出現「Invalid hook call」。多半是套件重複安裝，用 [Ch 5](./05-modules.md) 的 `npm ls` 找。

## 進階：再往深一層

### 為什麼可以打斷，結果還是對的

`ch14/fuzz.ts` 做了一個不友善的測試：把時間片設成 0，每做一個節點就讓出，然後在任意時刻插入 2000 次更新：

```text
通過  上一章的 3000 棵隨機樹：2888 次畫面有變
通過  2000 次更新一直打斷渲染，結果沒有少算：40 格都對，Cell 共執行 3263 次
通過  effect 沒有重複登記
```

一個更新都沒有掉，靠的是三條規矩：

1. 渲染不修改畫面上那棵樹，只讀它。
2. 更新先進佇列，提交成功才清掉。
3. 渲染沒有副作用，重來幾次都一樣。

前兩條由渲染器保證，第三條要靠**寫元件的你**。官方文件反覆強調「元件必須是純函式」，原因就在這裡：渲染器保留了「呼叫你好幾次、丟掉其中幾次」的權利。開發版的 StrictMode 故意把元件呼叫兩次，就是在幫你檢查這一條，[Ch 15](./15-render-and-commit.md) 會看到。

### 切不開的部分

切割的單位是「一個元件」。如果單一個元件自己就要算 200 毫秒，讓出沒有插手的機會，點擊還是要等 200 毫秒。所以 `startTransition` 救不了一個巨大的 `sort`，那要靠快取、搬到 Worker，或少算一點。

提交也切不開。一次插入一萬個 DOM 節點，加上隨後的版面計算，照樣卡住。這時該做的是少畫（虛擬清單、`content-visibility`）。

### 從這裡到練習 C

[練習 C](./practice-c-extend-mini-react.md) 會請你替這個迷你版加上 context、`memo`、`useMemo` 與批次更新。需要的接縫都在：`slot()` 可以拿來做新的 hook；`parent` 指標可以一路往上找 Provider；`step()` 是決定「這棵子樹要不要跳過」的地方；`schedule()` 是唯一啟動渲染的地方。

做完之後有一個不錯的驗收方式。寫這一章時我們試過：補上這幾樣之後，全課的排程板 v1 可以整個跑在迷你版上，換日期、選時段、送出預約、看報表都正常。

## 動手練習

1. **先預測**。`n` 是 0，按一下會變成多少？

   ```tsx
   onClick={() => { setN(n + 1); setN((x) => x + 1); setN(n + 1); }}
   ```

   <details>
   <summary>參考解答</summary>

   1。佇列依序是「設成 1」「加一」「設成 1」，套用的過程是 1、2、1。最後一個直接給值，前面算了什麼都被蓋掉。混用兩種寫法幾乎都是錯誤，審查時看到就問意圖是什麼。

   </details>

2. **讓迷你版大聲地錯**。修改 `callComponent`，hook 的數量和上次不同就丟例外，並寫出元件名稱。

   <details>
   <summary>參考解答</summary>

   ```ts
   try {
     const children = type(fiber.props), before = fiber.old?.hooks.length ?? fiber.hooks.length;
     if (fiber.hooks.length !== before) throw new Error(`${type.name} 這次用了 ${fiber.hooks.length} 個 hook，上次是 ${before} 個`);
     return children;
   } finally { current = null; }
   ```

   得到「Conditional 這次用了 3 個 hook，上次是 4 個」。它抓不到數量相同、順序對調的情況。React 開發版會另外記下每一格是哪一種 hook，種類對不上就警告「React has detected a change in the order of Hooks」。兩個都是 `useState` 時連這個也看不出來，所以 lint 規則仍然必要。

   </details>

3. **用現有的 hook 做 `useReducer`**。`dispatch` 要永遠是同一個函式。

   <details>
   <summary>參考解答</summary>

   ```ts
   function useReducer<S, A>(reducer: (s: S, a: A) => S, initial: S): [S, (a: A) => void] {
     const [state, setState] = useState(initial);
     const [dispatch] = useState(() => (action: A) => setState((previous) => reducer(previous, action)));
     return [state, dispatch];
   }
   ```

   `dispatch` 只在第一次渲染建立，之後從格子裡拿。它用函式更新，所以不需要知道目前的 `state`。限制是它永遠用第一次的 `reducer`；如果 reducer 會讀 props，就會讀到舊的。React 的做法是把動作放進佇列，渲染時才用當次的 reducer 去算。

   </details>

## 本章重點整理

- hook 靠「哪個元件正在執行」加上「第幾次呼叫」找到自己的格子，所以順序不能變。
- `set` 把更新放進佇列並通知渲染器，不會改掉手上的變數；新值要從舊值算時傳函式。
- effect 在渲染時登記、提交後執行，先清理完舊的，再執行新的。
- fiber 用三個指標取代呼叫堆疊，渲染因此可以暫停、重來、丟棄；提交不行。
- 可中斷不會減少工作量。真的 React 預設也不讓出，要用 Transition 標明「不急」。

## 自我檢核

- [ ] 能畫出 hook 陣列，解釋放進 `if` 之後哪一格拿錯、為什麼沒有錯誤訊息也可能發生
- [ ] 能解釋為什麼更新要排佇列，不能直接改 state
- [ ] 能說明遞迴為什麼不能暫停，三個指標又怎麼解決
- [ ] 聽到「升級 React 就會自動變順」時，能說出要看什麼條件
- [ ] 能說出渲染必須沒有副作用的理由，並舉一個違反時的後果

## 延伸閱讀

- **[React Fiber Architecture](https://github.com/acdlite/react-fiber-architecture)** — Andrew Clark（React 核心成員，2016）
  - **讀哪裡**：「What is a fiber?」與「Structure of a fiber」
  - **學到什麼**：為什麼要重新實作呼叫堆疊，以及每個欄位的用途。當時是設計筆記，優先順序的部分後來改成 lanes
  - **前提知識**：讀完本章
- **[Why Do React Hooks Rely on Call Order?](https://overreacted.io/why-do-hooks-rely-on-call-order/)** — Dan Abramov（2018）
  - **讀哪裡**：「Flaw #2: Name Clashes」到「Flaw #4: The Diamond Problem」
  - **學到什麼**：用名字、用 Symbol 等替代方案各壞在哪裡，是很好的 API 設計討論
  - **前提知識**：讀完本章的 hook 陣列
- **[Queueing a Series of State Updates](https://react.dev/learn/queueing-a-series-of-state-updates)** — React 官方文件
  - **讀哪裡**：整篇；結尾的第二個挑戰會請你自己實作更新佇列
  - **學到什麼**：批次更新與函式更新的官方說法，剛好對照本章的 `for` 迴圈
  - **前提知識**：讀完本章
- **[useTransition](https://react.dev/reference/react/useTransition)** — React 官方文件
  - **讀哪裡**：「Caveats」，特別是關於打斷與文字輸入框的兩點
  - **學到什麼**：哪些更新可以標成不急，哪些不行
  - **前提知識**：看過本章的量測；細節留到 Ch 28

你已經有一個能動的模型了。下一章回到真的 React，用同樣的眼光看它什麼時候渲染、什麼時候跳過、什麼時候才輪到瀏覽器畫。

→ [Ch 15 — React 的渲染與提交](./15-render-and-commit.md)
