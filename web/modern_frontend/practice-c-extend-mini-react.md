# 練習 C — 替迷你 React 加上 context 與 memo

> **目標**：把 Ch 12–18 學到的東西拼起來，替 Ch 14 的迷你 React 補上批次更新、context、`useMemo` 與 `memo`。完成後，整個排程板能跑在你寫的 React 上，而且你說得出「跳過渲染」之前要確認哪幾件事。

> **環境**：`lab/`、Node 26.11、React 與 react-dom 19.3.1（正式版）、jsdom 31.3。檢查器在 Node 裡跑，不開瀏覽器，一次約一秒；最後的整板驗收才會用到 Chromium 161。

## 背景與動機

阿哲在排程板上替 `Row` 加了 `memo`，搜尋變快了。隔天有人回報：某一列切換語言之後還是舊的文字。第一個猜測是「`memo` 擋住了 context」，於是有人提議把 `memo` 全部拿掉。

猜測對不對？真的 React 不會這樣，問題出在別的地方。可是要回答得有把握，光背「context 會穿過 memo」不夠，得知道**它憑什麼穿得過去**。

[Ch 14](./14-mini-react-hooks.md) 的迷你版每次都從根開始重跑所有元件，所以從來沒有這個問題。這個練習要你親手加上「跳過」。跳過是渲染器裡最容易寫錯的一段：少檢查一件事，畫面不會報錯，只會停在舊的內容。做完之後，你看到任何「畫面沒更新」的問題，會知道該往哪幾個方向找。

## 先建立直覺

想像年底盤點一間倉庫。每個棧板都用膠膜封好，外面貼著內容清單。

- 清單和去年一樣，就不拆封，直接在盤點表上抄去年的數字。這是 `memo`：比對外面的清單（props），相同就沿用。
- 但有兩種情況，外面的清單沒變，還是得拆。一是**裡面的人舉手了**：棧板裡某個箱子自己登記了異動（state 更新）。二是**倉庫的規定改了**：裡面有箱子標示「單位依公告」，而公告換了（context）。

```
           props 相同？ ──否──▶ 拆開重做
              │是
     裡面有人的 state 要更新？ ──是──▶ 拆開
              │否
     裡面有人讀的 context 換值了？ ──是──▶ 拆開
              │否
           整個沿用
```

類比失準的地方：倉庫的箱子是分開的，樹上的節點卻互相用指標連著。沿用舊的子樹，等於把舊樹的一根樹枝接到新樹上，接頭沒接好，後面就會讀到舊樹的東西。

## 任務規格

### 開始

```bash
cd web/modern_frontend/lab
cp -R practice-c/starter practice-c/my-react
node practice-c/check.ts practice-c/my-react
```

`react.ts` 就是 Ch 14 的完整程式，最後面多了五個只會丟例外的函式。你可以改檔案裡的任何地方。

### 要加的東西

| 名稱 | 行為 |
|---|---|
| 批次更新 | 同一段程式裡呼叫幾次 `set` 都只渲染一次，`await` 之後的那一段也一樣。呼叫 `set` 之後，DOM 還是舊的 |
| `createContext(預設值)` | 回傳的東西可以直接當元件用：`jsx(Theme, { value: "暗", children })` |
| `useContext(Theme)` | 往上找最近的 Provider；沒有就用預設值 |
| `memo(元件)` | props 淺比較相同就跳過整棵子樹：元件不執行、DOM 不碰、effect 不動 |
| `useMemo(算, 依賴)` | 依賴沒變就回傳**同一個**結果 |
| `useCallback(函式, 依賴)` | 用 `useMemo` 寫，一行 |

「淺比較相同」的定義：欄位的名稱與數量相同，而且每個值用 `Object.is` 比都相同。`{ a: 1 }` 和 `{ a: 1, b: undefined }` 不同。

### 必須做到

1. 跳過的子樹裡，任何一個元件的 state 更新都要生效，而且原本的 state 不能丟。
2. 跳過的子樹裡，讀過的 context 換了值就要更新。
3. 跳過的列換了位置，或前面插入新的一列，DOM 的順序要正確。
4. 跳過的子樹之後被移除，effect 要清理。
5. 原有的功能不能壞，包括渲染途中讓出、被新的更新打斷。

### 不用做

第二個參數（`memo(元件, 自訂比較)`）、`use()`、lanes、`useReducer`、`useSyncExternalStore`。也不用追求「只重跑真正需要的那一個元件」，那是延伸挑戰。

### 不可以

匯入 `react` 或 `react-dom`（型別除外）。

## 期望輸出範例

起點全部失敗：

```text
失敗  批次：同一個處理函式裡的更新只渲染一次：三次給值之後 [畫面, App 執行次數]：要 ["1+0",2]，得到 ["1+0",4]
失敗  隨機：400 輪換列、換主題、加一混在一起，結果都對：還沒寫：createContext
0/12 通過
```

第一行的讀法：畫面是對的（`1+0`），但 `App` 執行了四次，應該是第一次加上更新後的一次，共兩次。

全部完成時是 `12/12 通過`。接著用你的 React 跑整個排程板：

```bash
node practice-c/board.ts practice-c/my-react
```

```text
迷你版＋排程板 v1：26.9 kB，打一個 r，格子重算 2880 次
迷你版＋拆開 context、列加 memo：27.2 kB，打一個 r，格子重算 0 次
真的 React＋排程板 v1：91.8 kB，打一個 r，格子重算 2880 次
真的 React＋拆開 context、列加 memo：92.0 kB，打一個 r，格子重算 0 次
操作一輪：12月3日週四｜訂好了｜週會、客戶簡報（Kevin）、面談｜Seoul	8%
通過  換日期、選時段、送出、報表，四種組合結果相同
通過  迷你版上，memo 與 context 真的省下重算
```

（大小是 gzip 後的 JavaScript，其中約 22 kB 是報表用的 zod。）

[Ch 18](./18-context-external-store.md) 拆 context、加 `memo` 來修 FE-04。同一份修改放到你寫的 React 上，一樣從 2880 次降到 0。那個最佳化靠的就是你剛寫的這不到一百行。

### 這 12 項憑什麼算數

同一份測試也能跑在真的 React 上：

```bash
node practice-c/check.ts --impl react
```

也是 `12/12 通過`。這一步是在檢查**測試本身**。我寫第一版時有兩項不過，錯的都是測試：一項是我把預期的文字寫錯；另一項是我認定「外層的 context 換值時，讀內層 Provider 的元件不該重跑」，真的 React 卻重跑了。畫面沒錯，只是多做一次。要求你做得比 React 還嚴格並不合理，所以那一項改成只看畫面。這件事後面會再提到。

## 如果你卡住了

1. **批次更新不知道改哪裡**：`schedule` 是唯一啟動渲染的地方。`set` 不要直接呼叫它，改成「約好等一下做，已經約過就不再約」。用 `queueMicrotask`，它會在目前這段程式跑完之後執行（[Ch 3](./03-event-loop.md)）。
2. **Provider 需要特別的節點種類嗎**：不需要。想一想：一個把 `children` 原樣交回去的函式元件，它的 fiber 上有沒有你要的 `value`？
3. **`memo` 該記在哪裡**：`step` 手上只有 `fiber.type`。讓 `memo()` 回傳一個新的函式，身上多一個記號，`step` 就認得出來。
4. **跳過之後畫面正常，按按鈕卻沒反應**：更新排進佇列了，但那個元件在被跳過的子樹裡，沒有人去看它的佇列。跳過之前要先看一遍。
5. **換了 context，讀到的還是舊值**：從讀的那個元件沿著 `parent` 往上走，手動走一次，看看走到的是新樹還是舊樹。
6. **`state` 莫名其妙歸零**：沿用的子節點，`old` 已經是 `null`。如果 `step` 又走進去，`slot` 會以為是第一次渲染。

## 實作步驟建議

### Step 1：批次更新

讓 `set` 只排佇列並約定一次渲染。有一個地方要小心：`schedule` 第一行檢查「渲染途中不能更新 state」，靠的是 `current` 不是 `null`。等到微任務執行時，元件早就跑完了，`current` 一定是 `null`。檢查要留在呼叫 `set` 的當下。

忘記的話會怎樣？寫一個在渲染時呼叫 `set(1)` 的元件試試看。原本立刻丟例外；檢查移走之後，我設的上限是十萬次，它就跑滿十萬次。每一次都在微任務裡，瀏覽器完全沒有機會喘息，整個分頁卡死。

輸出：2/12。

### Step 2：`createContext` 與 `useContext`

照提示 2 做，從目前的 fiber 沿著 `parent` 往上找。

輸出：3/12。

### Step 3：`useMemo`，以及什麼都不做的 `memo`

`useMemo` 用 `slot()` 拿一格，存「結果」和「當時的依賴」。

`memo` 先寫成把元件原樣交回去：`export const memo = (component) => component`。跑一次檢查器：

```text
失敗  context：值變了，隔著 memo 也會更新：值沒變時 Reader 執行次數：要 1，得到 3
失敗  memo：props 淺比較相同，整棵子樹不執行，DOM 也不碰：畫三次的執行次數：要 {"Row":1,"Leaf":1,"Plain":3}，得到 {"Row":3,"Leaf":3,"Plain":3}
7/12 通過
```

（五項失敗，節錄兩項。）紅掉的項目，紅的都是**次數**，沒有一項是畫面錯。`memo` 只能是最佳化：拿掉它，程式要照常正確，只是比較慢。[官方文件](https://react.dev/reference/react/memo)也這樣要求：少了它就不能正常運作，要先找出根本的問題。如果有元件「拿掉 `memo` 就壞了」，bug 就在那個元件裡。

輸出：7/12。

### Step 4：跳過，先不管後果

在 `step` 開頭判斷：有舊節點、是 `memo`、props 相同，就把舊的 `child` 和 `hooks` 接過來，不往下走。

```text
失敗  context：值變了，隔著 memo 也會更新：換值之後：要 "暗"，得到 "亮"
失敗  memo：props 淺比較相同，整棵子樹不執行，DOM 也不碰：第二、三次動到 DOM 的次數：要 0，得到 2
失敗  memo：跳過之後，裡面的 state 還在，也還能更新：跳過兩次之後（10 接著 1）：要 "101"，得到 "100"
7/12 通過
```

（同樣是節錄。）分數和上一步一樣，性質完全不同。這次紅的是**畫面**：該暗的還是亮的，按了按鈕數字不動。沒有例外，沒有警告。

### Step 5：跳過之前先問一遍

走訪舊的子樹，檢查兩件事：有沒有哪個 hook 的佇列不是空的；有沒有哪個元件讀過的 context，現在的值和當時不同。第二件事需要 `useContext` 在讀的時候順手記下「讀了誰、讀到什麼」。

查「現在的值」要沿著 `parent` 往上走，所以要先把沿用的孩子的 `parent` 指到新的節點。

輸出：11/12。

### Step 6：提交時也跳過

剩下的一項是「動到 DOM 的次數：要 0，得到 2」。提交時照常走進沿用的子樹，每個節點的 `old` 是 `null`，於是所有屬性都被當成新的，重設一次。多半看不出差別，但寫成 `<details open={false}>` 的區塊，使用者手動展開之後會被關起來（實測）。

讓 `commit` 遇到沿用的節點就不往下走。可是不能直接 `return`，它還有兩個責任：整塊需要搬動時要搬，並且要告訴左邊的兄弟「插在誰前面」。

輸出：12/12。

## 從變紅的項目反推原因

`practice-c/teeth.ts` 把參考解答弄壞 15 種。挑幾種對照：

| 寫法 | 變紅的項目 | 檢查器看到什麼 |
|---|---|---|
| 跳過前不看底下的佇列 | 裡面的 state、隨機 | 按了沒反應：要 `101`，得到 `100` |
| 跳過前不看 context | 兩項 context、隨機 | 要「暗」，得到「亮」 |
| 孩子沒有指回新的父節點 | 同上，一模一樣 | 沿著舊樹往上找，找到的是舊的 Provider |
| 忘記帶走 `hooks` | 裡面的 state、隨機 | 要 `113`，得到 `103`：元件自己的 state 歸零 |
| 跳過之後還是往下走 | 六項 | effect 沒有清理、state 遺失、次數不對 |
| 沿用的子樹沒有跟著搬 | 換順序、隨機 | 該在最前面的那列還在最後 |
| 沒有回報插在誰前面 | 換順序、隨機 | 新的一列跑到最後面 |
| 用 `===` 比 props | props 淺比較 | `NaN` 永遠不等於自己，那一列永遠不會跳過 |
| 只檢查新的 props 有哪些欄位 | props 有任何不同 | 少了一個比對的方向，多出來的欄位沒被發現 |
| 旗標沒有放下 | 四項 | 只有第一次更新有效，之後全部沒反應 |

第二和第三列的症狀完全相同，原因卻不同：一個沒檢查，一個檢查了但問錯人。遇到這種情況，在 `read` 裡印出每一步走到的節點，比猜快。

「忘記帶走 hooks」那次，隨機測試的訊息是「畫面對，但 effect 登記的列不對」。舊的 hook 連同清理函式一起不見了，列離開畫面時沒有人去斷線。只看畫面的測試抓不到這一類。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作</summary>

完整檔案在 `lab/practice-c/solution/react.ts`，323 行，比 Ch 14 多不到八十行。這裡只列有改的部分。

**型別與欄位**：

```ts
export type Component = ((props: Props) => Child) & { memo?: boolean };

// Fiber 多兩個欄位，makeFiber 給初始值 new Map() 與 false
  reads: Map<Context<unknown>, unknown>; // 這次渲染讀了哪些 context、各讀到什麼
  reused: boolean; // 整棵子樹沿用上一次的，提交時不用往下走
// Root 多一個欄位
  batched: boolean; // 已經約好在這個任務結束時渲染
```

**批次更新**，`useState` 的 `set` 改成呼叫 `batch(root)` 再排進佇列：

```ts
function batch(root: Root): void {
  if (current) throw new Error("渲染途中不能更新 state"); // 要在這裡檢查，等到微任務裡就看不出來了
  if (root.batched) return;
  root.batched = true;
  queueMicrotask(() => { root.batched = false; schedule(root); });
}
```

**context**：

```ts
/** Provider 就是一個把 children 原樣交回去的元件，值留在它的 props 裡。 */
export type Context<T> = Component & { initial: T };
export function createContext<T>(initial: T): Context<T> {
  return Object.assign((props: Props) => props.children, { initial });
}

function read<T>(context: Context<T>, from: Fiber): T {
  for (let at: Fiber | null = from; at; at = at.parent) if (at.type === context) return at.props.value as T; // 只有它的 Provider 會用這個型別
  return context.initial;
}

export function useContext<T>(context: Context<T>): T {
  if (!current) throw new Error("hook 只能在元件執行時呼叫");
  const value = read(context, current.fiber);
  current.fiber.reads.set(context, value);
  return value;
}
```

**`useMemo` 與 `memo`**：

```ts
export function useMemo<T>(make: () => T, deps: readonly unknown[]): T {
  const hook = slot(() => null), last = hook.state as { value: T; deps: readonly unknown[] } | null; // 這一格只有這裡會寫
  if (last && sameDeps(last.deps, deps)) return last.value;
  const value = make();
  hook.state = { value, deps };
  return value;
}
export const useCallback = <F>(fn: F, deps: readonly unknown[]): F => useMemo(() => fn, deps);

/** 包一層新的函式，才不會改到原本的元件；沒包 memo 的地方照舊。 */
export const memo = (component: Component): Component => Object.assign((props: Props) => component(props), { memo: true });
```

（`sameDeps` 是從 `useEffect` 抽出來共用的比較函式。）

**跳過**，`step` 開頭多一層判斷：

```ts
function step(fiber: Fiber, root: Root): Fiber | null {
  if (!reuse(fiber)) {
    if (typeof fiber.type === "function") reconcile(fiber, callComponent(fiber, fiber.type, root));
    else if (fiber.type !== TEXT) reconcile(fiber, fiber.props.children);
    if (fiber.child) return fiber.child;
  }
  // 後半不變：往右，再往上
}

/** memo 的元件：先照「整棵沿用」接好，再檢查底下有沒有事要做；有的話拆掉重來。 */
function reuse(fiber: Fiber): boolean {
  const { old, type, props } = fiber;
  if (!old || typeof type !== "function" || !type.memo || !sameProps(old.props, props)) return false;
  fiber.child = old.child;
  fiber.hooks = old.hooks;
  fiber.reads = old.reads;
  for (const kid of kids(fiber)) kid.parent = fiber; // 往上找 Provider 時，才會走到新的這棵樹
  if (!busy(fiber)) return (fiber.reused = true);
  fiber.child = null;
  fiber.hooks = [];
  fiber.reads = new Map();
  return false;
}

/** 這棵子樹裡，有沒有人的 state 要更新，或讀過的 context 已經換了值。 */
function busy(fiber: Fiber): boolean {
  if (fiber.hooks.some((h) => h.queue.length > 0)) return true;
  for (const [context, value] of fiber.reads) if (!Object.is(value, read(context, fiber))) return true;
  return kids(fiber).some(busy);
}

function sameProps(a: Props, b: Props): boolean {
  const names = Object.keys(a);
  return names.length === Object.keys(b).length && names.every((n) => Object.hasOwn(b, n) && Object.is(a[n], b[n]));
}
```

**提交**，`commit` 開頭加一段，`settle` 遇到沿用的節點不往下走，並把 `reused` 歸零：

```ts
  if (fiber.reused) { // 裡面都不用改，但整塊可能要搬，也要告訴左邊的兄弟插在誰前面
    for (const dom of doms(fiber).toReversed()) { if (move) parent.insertBefore(dom, before); before = dom; }
    return before;
  }

/** 這個節點在父 DOM 底下佔了哪幾個。元件自己沒有 DOM，要問孩子。 */
function doms(fiber: Fiber): Node[] {
  return fiber.dom ? [fiber.dom] : kids(fiber).flatMap(doms);
}
```

**解答說明**

**先接好，再檢查，不行就拆。** `busy` 要沿著 `parent` 往上讀 context，孩子必須先接在新樹上，才讀得到新的 Provider。把順序倒過來寫會短一點，但檢查的對象就是舊樹，永遠得到「沒變」。

**改了舊樹孩子的 `parent`，草稿作廢時怎麼辦？** 這是唯一動到舊樹的地方。渲染途中只會從草稿的節點往上走，舊樹的 `parent` 沒有人讀；下次重打草稿，又會重新指一次。Ch 14 的規矩是「不修改畫面上那棵樹」，這裡破例，所以要能說明為什麼安全。隨機測試就是為此而寫：它把時間片設成 0，每做一個節點就讓出，再從中間插進更新。

**`memo` 包一層新函式，沒有直接在元件上加記號。** 直接寫 `component.memo = true` 會改到傳進來的函式，別的地方沒包 `memo` 的用法也一起被改。

**context 沒有自己的節點種類。** Provider 是一般的函式元件，`step`、`reconcile`、`commit` 一行都不用改。代價是每次讀都要往上走一遍，樹很深、讀的人很多時會慢。真的 React 在往下走的途中把目前的值放進一個堆疊，讀取是常數時間。

**`busy` 每次都走完整棵子樹。** 沒有事的時候成本和子樹大小成正比，只是比重跑元件便宜。真的 React 在 `set` 的當下就沿著父節點往上標記（`childLanes`），所以判斷「底下有沒有 state 要更新」只看一個欄位。

</details>

## 和真的 React 差多少

`practice-c/compare.ts` 數三份實作各執行了哪些元件。「另一種寫法」在 `practice-c/alt/`，結構比較接近真的 React：

```text
memo 底下的 Counter 按一下
  參考解答    Row 1、Leaf 1、Counter 1
  另一種寫法  Row 0、Leaf 0、Counter 1
  真的 React  Row 0、Leaf 0、Counter 1
context 換值，隔著 memo
  參考解答    Middle 1、Reader 1
  另一種寫法  Middle 0、Reader 1
  真的 React  Middle 0、Reader 1
外層換值，Reader 讀的是內層
  參考解答    Island 0、Reader 0
  另一種寫法  Island 0、Reader 0
  真的 React  Island 0、Reader 1
```

三份的畫面都一樣，差在多做了多少。

**前兩組**，參考解答發現底下有事，就把整個 `Row` 重跑一遍。真的 React 分得更細：`Row` 自己沒事，就沿用它上次的輸出，一路走到真正要更新的那一個。

**第三組反過來**，真的 React 多跑了一次。`Reader` 讀的是內層固定的值，外層換值和它無關。原因在 `propagateContextChanges`：它往下找「有沒有人讀過這個 context」，找到就標記，途中遇到另一個 Provider 也不會停下來，沒有分辨讀到的是哪一層。多跑一次不會讓畫面出錯，所以這不算 bug。這是 19.3.1 的行為，之後可能改變。

這也是為什麼測試只該鎖住**保證過的行為**。「讀到正確的值」是保證；「剛好執行幾次」多半不是。React 官方文件對 `memo` 也留了後路：它是效能最佳化，不保證一定跳過（2026-12-29 查）。

回到開頭阿哲的問題：某一列切換語言後還是舊的文字。現在你知道 `memo` 擋不住 context，可以直接排除。該查的是**那個文字是不是用 context 讀的**。如果是從模組變數讀的，或在外層算好之後存進沒列依賴的 `useMemo`，React 都無從知道它變了。

## 測試用例

| 情境 | 預期 | 說明 |
|---|---|---|
| 沒有 Provider；一層；兩層巢狀 | 預設值；外層的值；內層的值 | 找最近的 |
| 跳過兩次之後，外層換值 | 讀的元件更新 | 只跳過一次測不出接錯樹的問題 |
| `memo` 裡面有 Provider，兩個 context 各換一次 | 內層的不動，外層的更新 | |
| 相同的 props 畫三次，其中一個是 `NaN` | 元件執行 1 次，DOM 變動 0 次 | |
| `{a:1}` → `{a:1,b:undefined}` → `{a:1,c:undefined}` → `{a:1}` | 每次都重跑 | 三種只比一邊會漏掉的情況 |
| 內容相同的另一個物件 | 重跑 | 淺比較只看是不是同一個 |
| 跳過兩次，再按深處的按鈕 | 從原本的數字往上加 | |
| `abc` → `Xabc` → `cXab`，每列兩個 DOM | 順序正確，沿用原本的節點 | |
| 沒有依賴陣列的 effect，跳過兩次後移除 | 連線、斷線各一次 | 有執行就會重連 |
| 一個處理函式裡更新兩個元件 | 各渲染一次 | |
| `await` 之後更新兩個 state | 合成一次渲染 | |
| 400 輪隨機的換列、換主題、加一 | 每輪都等於直接算出來的答案 | 時間片設成 0，專門打斷渲染 |

### 檢查器自己可靠嗎

```text
另一種寫法（alt/）：全綠
15 種壞法都抓得到，合理的寫法沒有被擋
```

兩個方向都要驗證。壞的要變紅，才知道它有牙齒；另一種合理的寫法要全綠，才知道它沒有把「和我寫得不一樣」當成錯誤。

第一個方向真的抓到過問題。「提交時照常走進沿用的子樹」這一種，一開始是 0 項變紅。我補了一項「DOM 變動次數要是 0」，再跑，還是 0 項。`MutationObserver` 的紀錄在微任務裡就送出去了，等渲染結束才呼叫 `takeRecords()`，拿到的永遠是空的。那項檢查印出漂亮的 0，其實什麼都沒量到。如果沒有故意弄壞那一步，它會一直綠下去。

它沒有檢查的事：渲染途中呼叫 `set` 會不會丟例外。真的 React 允許元件在渲染時更新自己，兩邊行為不同，放進共用的測試並不合適。Step 1 的提醒要靠你自己試。

## 延伸挑戰（加分）

- **只重跑需要的那一個**：讓 `compare.ts` 的前兩組變成 `Row 0`、`Middle 0`。提示：節點上多存一份「元件上次的回傳值」。元件自己沒事時，拿它當這次的輸出繼續往下走；而沒有包 `memo` 的元件，如果 props 是**同一個物件**，也可以跳過。做完對照 `practice-c/alt/react.ts`。
- **`children` 當 props 傳**：上一項做完後，`<Shell>{children}</Shell>` 的 `Shell` 更新自己的 state 時，`children` 會不會重跑？用 [Ch 15](./15-render-and-commit.md) 的說法解釋。
- **略過相同的值**：`setN(n)` 給了和現在一樣的值時不渲染。先想清楚：佇列裡已經有別的更新時，「現在的值」是哪一個？
- **量量看值不值得**：把 `Row` 的內容改成一個 `<span>`，比較有沒有 `memo` 的時間。比對 props 也要花時間，元件夠便宜時，跳過不一定划算。

## 自我檢核

- [ ] `node practice-c/check.ts practice-c/my-react` 顯示 12/12 通過
- [ ] `node practice-c/board.ts practice-c/my-react` 顯示 2/2 通過，排程板真的跑在你的 React 上
- [ ] 能不看筆記說出：props 相同時，還要確認哪兩件事才能跳過，漏掉各會看到什麼症狀
- [ ] 能解釋 context 憑什麼穿得過 `memo`
- [ ] 能說明「測試也拿去跑真的 React」和「故意弄壞解答」各自防的是哪一種錯
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自的取捨

渲染的來龍去脈到這裡告一段落。下一個 Part 換到使用者看得見、碰得到的那一面，從樣式怎麼決定誰贏開始。

→ [Ch 19 — CSS 策略：層疊、範圍與產生方式](./19-css-strategies.md)
