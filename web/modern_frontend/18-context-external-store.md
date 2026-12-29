# Ch 18 — Context 與外部 store：誰該跟著重新渲染

> **目標**：看到一個 context 或 store，能預測它改變時哪些元件會重跑；重跑太多時，能依成本從低到高選一種改法，並用次數證明有效。

> **環境**：`lab/ch18/`、React 與 react-dom 19.3.1、zustand 5.1.1、Chromium 161。次數可以重現；毫秒數每次不同。

## 為什麼需要這個？

排程板有 60 間會議室時，在搜尋框打一個 `r`。每間的名字都含 r，所以畫面一個字都不會變。程式卻做了這些事：

```bash
node ch18/slots.ts
```

```text
每欄是 Board／Row／Slot 執行的次數
v1：打一個字 2／120／2880，換選一格 1／60／1440，別人取消一筆 1／60／1440
前三章：打一個字 1／60／1440，換選一格 1／60／1440，別人取消一筆 1／60／1440
```

第一行是原始版本，2880 個格子函式白跑。第二行疊上前三章的修改，[Ch 16](./16-where-state-lives.md) 拿掉多餘的 effect，少了一輪，剩 1440。這是 FE-04。

最直覺的修法是「包 `memo`」，[Ch 15](./15-render-and-commit.md) 才說過它會跳過 props 沒變的元件。於是把 `Row` 和 `Slot` 都包起來：

```text
只加 memo：打一個字 1／60／1440，換選一格 1／60／1440，別人取消一筆 1／60／1440
```

一次也沒省到，還多付了比較 props 的工夫。這種「照教學加了 `memo`，數字沒動」的情況很常見。原因不在 `memo`，在格子拿資料的方式：它們都讀同一個 context。

## 先建立直覺

一棟六十戶的大樓，管理室要通知住戶。

- **一支廣播喇叭**。包裹到了、電梯維修、三樓忘了關燈，全部用它播。每一戶每次都要停下手邊的事，聽完才知道和自己無關。
- **分成幾個頻道**。包裹、維修、鄰居，各播各的，住戶只接需要的頻道。
- **按門鈴**。住戶先登記「有我的包裹才叫我」，管理室每次先對過名單，只按該按的那一戶。

```
一支喇叭              分頻道                 登記條件
 ┌─▶ 全部住戶          搜尋 ─▶ 1 戶           改變 ─▶ 對 60 張名單
 改變                  資料 ─▶ 60 戶                    └─▶ 只叫 2 戶
 └─▶（1440 格都聽到）   選取 ─▶ 1 戶
```

第一種是 v1 的 context，第二種是拆分 context，第三種是外部 store 加上 selector。關上家門（`memo`）擋得住鄰居來敲門，擋不住接進屋內的喇叭。

類比失準的地方：對名單也要花時間。登記的人有一千四百個，每次改變就要對一千四百次，只是每次都很便宜。

## 核心：context 只有一條傳播規則

先看它的三個零件：

```tsx
const ThemeContext = createContext("淺色");          // 一、建立，括號裡是沒有 Provider 時的預設值

<ThemeContext value={theme}>…</ThemeContext>       // 二、提供，底下多深都讀得到

const theme = useContext(ThemeContext);            // 三、讀取，拿到上面最近的那個 Provider 的值
```

> **語法速讀**：React 19 起，context 物件本身就能當標籤用。舊程式會寫成 `<ThemeContext.Provider value={…}>`，意思一樣。

它解決的是「一層一層傳 props」：中間那些元件不必經手自己不用的東西。注意它**沒有儲存任何東西**，值還是住在某個元件的 `useState` 裡。context 是管線，水從別的地方來。

傳播的規則只有一條：**Provider 的 `value` 用 `Object.is` 比較，變了，底下所有讀它的元件都重跑。** `Reach.tsx` 把它拆成三個動作來量。中間層包了 `memo` 而且沒有 props：

```text
主題字串換掉：讀主題的 1
物件裡的主題換掉，名字沒變：只用名字的 1
Provider 重跑，值都沒變：沒有任何元件執行
```

**第一行**：中間層沒跑，讀的人照跑。更新跳過中間、直接送到讀的人手上。官方文件寫得很清楚：用 `memo` 跳過渲染，擋不住子元件收到新的 context 值。

**第二行**是最容易忽略的。那個元件寫的是 `const { name } = useContext(User)`，只用名字，名字也沒變。但 React 看不到你解構了哪些欄位，它只知道你讀了這個 context，而整個物件換了。context 沒有「只訂閱一部分」。

**第三行**：值是同一個，就什麼都不傳。所以 `value` 的參考穩不穩定，決定一切。

### 套回 v1

```tsx
<Context value={{ me: "yijun", date, setDate, rooms, bookings, reload, query, setQuery, selection, setSelection }}>
```

三件壞事同時發生。大括號每次都建立新物件，所以每次重跑都算「變了」。十個欄位裡最常變的是 `query`，每個按鍵一次。而讀它的有誰？`Slot` 為了知道自己有沒有被選，讀了整包，一共 1440 個。

所以診斷時問兩個問題：**這個 context 裡變得最快的是什麼？讀它的元件最多的是誰？** 兩個答案不該同時出現在一個 context 裡。

## 第一種改法：依「多常變」拆開

拆成四個：資料（換日期或有人改預約才變）、搜尋（每個按鍵）、選取（每次點擊）、改選取的函式（永遠不變）。

拆完量一次，搜尋仍然讓六十列全部重跑：

```text
拆了 context，value 每次重建：打一個字 1／60／0，換選一格 1／60／2，別人取消一筆 1／60／0
```

這一版（`ch18/loose`）把四個 state 留在同一個 `BoardProvider` 裡。打字改了 `query`，`BoardProvider` 重跑，`<DataContext value={{ me: "yijun", date, … }}>` 又是一個新物件。資料一個字都沒變，讀資料的六十列還是收到通知。**拆開之後，每一份的 `value` 都要各自穩定，才算拆完。**

官方文件的做法是用 `useMemo` 包住每個物件。另一種不必記住任何依賴，靠的是 Ch 15 的外殼規則：讓每個 Provider 只擁有自己的 state，內容從 `children` 傳進來。

```tsx
function SearchProvider({ children }: { children: ReactNode }) {
  const [query, setQuery] = useState("");
  return <SearchContext value={{ query, setQuery }}>{children}</SearchContext>;
}

export function BoardProvider({ children }: { children: ReactNode }) {
  return (
    <DataProvider>
      <SearchProvider>
        <SelectionProvider>{children}</SelectionProvider>
      </SearchProvider>
    </DataProvider>
  );
}
```

打字時只有 `SearchProvider` 重跑。外面的 `DataProvider` 沒有動，它的 `value` 還是上次那個物件；裡面的 `children` 是同一個元素，也跳過。物件字面值還在，但**只在自己的 state 真的變了時才重建**。

這個寫法有一個前提：這些 Provider 的上層不會常常重跑。`App` 沒有任何 state，所以成立。若 Provider 放在會頻繁更新的元件底下，就要用 `useMemo`。

### 把值和改值的函式分開

`Slot` 需要 `setSelection`，但不需要知道選了誰。放在同一個 context 裡，它就會因為不關心的部分重跑：

```tsx
<SelectContext value={setSelection}>
  <SelectionContext value={selection}>{children}</SelectionContext>
</SelectContext>
```

`useState` 給的 `setSelection` 從頭到尾是同一個函式，所以只讀它的元件永遠不會被這個 context 叫醒。

預設值也有講究。這裡用 `undefined` 代表「外面沒有 Provider」，讀的時候直接丟錯；`null` 則是「有 Provider，目前沒有選取」。兩種情況混在一起，忘記包 Provider 的錯誤會變成「怎麼點都沒反應」。

## 第二種改法：只把那一小塊傳下去

context 拆好、`value` 穩定，還差一個動作：

```text
拆了，每格自己讀選取：打一個字 1／0／0，換選一格 1／2／1440，別人取消一筆 1／60／0
```

打字已經和格子無關。換選一格仍是 1440，因為每一格都讀「目前選了誰」，選取一變就全部收到，而真正要改樣子的只有兩格：舊的和新的。

再拆 context 也沒用，選取已經單獨一份了。換個方向想：格子需要的其實不是「選了誰」，是「**是不是我**」。讓上層先算好，傳布林值下去。

```tsx
// Board.tsx：每一列只拿到「自己哪一格被選」
<Row key={room.id} room={room} picked={selection?.room === room.id ? selection.start : null} />

// Row.tsx：每一格只拿到「是不是我」
<Slot key={t} room={room.id} start={t} on={picked === t} />
```

```text
ch18/app：打一個字 1／0／0，換選一格 1／2／2，別人取消一筆 1／60／0
```

現在 `memo` 終於派上用場。`Board` 讀到新的選取，建立六十個 `<Row>`，其中五十八個的 props 和上次相同，跳過；剩下兩列各比對二十四格，再跳過二十三格。最後執行的是一個 Board、兩列、兩格。

`memo` 要能跳過，props 就得是比得出「沒變」的東西。這裡有兩個刻意的選擇：

- `picked` 是字串或 `null`。如果改傳整個 `selection` 物件，換選時每一列的 props 都不同，六十列全部重跑。
- 預約不從 `Board` 傳。v1 傳的是 `bookings.filter(…)`，每次都是新陣列，`memo` 永遠比對失敗。改成 `Row` 自己讀資料的 context，在裡面篩選。

「別人取消一筆」那一欄是六十列都跑，格子零次。資料換了，每一列都得重算自己的預約，這是該做的工作。

這就是 `ch18/app/src/` 的四個檔案，沒有加任何套件，也沒有 `useMemo`。`useBoard()` 仍然保留，回傳合併後的全部內容，給只有一份的元件用：標題列、報表按鈕、表單、「這天由我訂的」。它們打字時會各多跑一次，四個元件而已，不值得改。

### 值得嗎？

次數從 1440 變 0 很漂亮，但次數不是使用者感覺到的東西。同一支腳本把 CPU 放慢四倍，量「從動作到 DOM 改完」：

```text
前三章：打字約 11 ms，換選約 11 ms；gzip 91.8 kB
ch18/app：打字約 4 ms，換選約 4 ms；gzip 91.9 kB
```

（節錄。各取最快的一次；機器忙的時候兩邊都會變大，看比例就好。）

慢四倍的裝置上省了 7 毫秒左右，在開發用的筆電上不到 2 毫秒。瀏覽器每 16 毫秒畫一格，60 間會議室的規模，使用者多半感覺不出差別。1440 個小函式其實很便宜。

那為什麼還要改？兩個理由。一是它的成本會跟著格子裡的內容成長，[Ch 22](./22-accessible-widgets.md) 要用方向鍵在格子間移動，按住不放時每秒會觸發幾十次。二是拆開之後，「誰依賴什麼」寫在程式裡，看 `Row` 只讀 `useData()` 就知道搜尋和它無關。如果這兩點在你的專案都不成立，維持原狀也是合理的決定。[Ch 38](./38-performance-profiling.md) 會談怎麼先量再改。

## 第三種改法：把 state 搬到 React 外面

props 傳遞有它的極限。需要「是不是我」的元件若散落在很深、很不同的地方，沒有一個 `Board` 可以順手幫忙算。這時需要的是**訂閱一小塊**，context 做不到，外部 store 可以。

store 就是 React 以外的一個物件，[Ch 4](./04-modern-javascript.md) 寫過 15 行的版本。加上一個 hook，三十行就完整了（`ch18/store/src/store.ts`）：

```ts
export function createStore<T extends object>(initial: T): Store<T> {
  let state = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => state,
    set(change) {
      state = { ...state, ...change }; // 不可變更新：舊的那份留著，正在渲染的元件還可能在讀它
      for (const fn of listeners) fn();
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => { listeners.delete(fn); };
    },
  };
}

export function useStore<T, S>(store: Store<T>, selector: (state: T) => S): S {
  return useSyncExternalStore(store.subscribe, () => selector(store.get()));
}
```

`useSyncExternalStore` 收兩個函式。第一個是「怎麼開始訂閱」，回傳「怎麼停止」，和 [Ch 17](./17-effects.md) 的 effect 是同一套。第二個叫 `getSnapshot`，回答「現在的值是什麼」。store 一有動靜，React 重新問一次，和上次的答案不同才重跑元件。

**selector** 就夾在這裡。格子問的問題變成：

```tsx
const on = useUi((s) => s.selection?.room === room && s.selection.start === start);
```

答案是布林值。選取改變時，1440 個 selector 全部執行，其中 1438 個的答案仍然是 `false`，元件不動。

```text
自寫 store：打一個字 1／0／0，換選一格 0／0／2，別人取消一筆 1／60／0
Zustand：打一個字 1／0／0，換選一格 0／0／2，別人取消一筆 1／60／0
```

連 `Board` 都不必跑了。第二行只換掉 `store.ts` 一個檔案，底下改用 Zustand，次數完全相同，gzip 後多 0.4 kB。打開 `node_modules/zustand/esm/vanilla.mjs`，核心也是三十行左右：一個變數、一個 `Set`、一個用 `Object.is` 比較的 `setState`。它的價值在旁邊那些東西：型別、開發工具、存進 `localStorage` 的外掛，以及有人維護。

**store 放在哪裡**：`ch18/store` 沒有把 store 寫在模組最外層，而是在 Provider 裡建立一份，用 context 遞下去：

```tsx
const [ui] = useState(() => createStore<Ui>({ query: "", selection: null }));
return <UiContext value={ui}>…</UiContext>;
```

context 的值是 store 物件本身，永遠不變，不會叫醒任何人；會變的內容由 store 通知。模組層級的 store 寫起來更短，但[一個模組只執行一次](./05-modules.md)：測試之間會互相污染，伺服器端渲染時（[Ch 31](./31-ssr-hydration-streaming.md)）甚至可能讓不同使用者共用同一份。

## 底層機制：兩種更新怎麼送到

context 的更新跟著**渲染**走。Provider 收到新值時，React 不會馬上通知任何人。等它往下走到一個「本來可以跳過」的元件，才往上檢查：路上有沒有哪個 Provider 的值變了？有，就往下找讀過它的元件，做上記號（`propagateParentContextChanges`）。中間層沒有記號，跳過；讀的人有記號，執行。

外部 store 的更新跟著**訂閱**走。`set` 直接呼叫每個元件登記的函式，由它們各自決定要不要排程。

```
context：Provider 重跑 ─▶ 值變了？ ─▶ 往下找讀的人 ─▶ 做記號 ─▶ 重跑
store ：set() ─▶ 逐一呼叫訂閱者 ─▶ 重問 getSnapshot ─▶ 答案變了？ ─▶ 重跑
```

差別在於，context 的值屬於某一次渲染，React 知道它是哪一版。store 的值隨時會變，React 管不到，於是有了下面的問題。

### 渲染到一半，值變了

[Ch 14](./14-mini-react-hooks.md) 說過，Transition 引發的渲染會分段。段與段之間瀏覽器可以處理別的事，包括改掉 store。`Tear.tsx` 有 40 格，每格花 5 毫秒，渲染到一半時把 store 從版本 1 改成版本 2：

```bash
node ch18/rules.ts
```

```text
手寫 useState＋useEffect
  第一次出現：版本 1 有 11 格、版本 2 有 29 格；半秒後：版本 1 有 11 格、版本 2 有 29 格
  格子共執行 40 次，畫面最久停住不到 100 ms
useSyncExternalStore
  第一次出現：版本 2 有 40 格；半秒後：版本 2 有 40 格
  格子共執行 80 次，畫面最久停住超過 150 ms
```

（11 和 29 怎麼分，每次會不同。）

同一個畫面出現兩個版本的資料，這種現象叫**撕裂**（tearing）。手寫版的寫法很多人用過：

```tsx
const [v, setV] = useState(() => store.get().version);
useEffect(() => store.subscribe(() => setV(store.get().version)), []);
```

半秒後它**還是**錯的。那 11 格在改變之前讀了值，訂閱卻要等提交之後才開始，改變發生在兩者之間，沒有人通知它們。只要 store 不再變動，就一直錯下去。

`useSyncExternalStore` 在提交前把每個 `getSnapshot` 重問一次，發現對不上，就丟掉這次的結果，從頭同步做一遍。所以格子執行了 80 次，第二輪不能被打斷，畫面停住比較久。官方文件把這個代價寫在注意事項裡：store 在 Transition 期間被改動時，那次更新會退回成會擋住畫面的更新。一致性是用可中斷換來的。

這也是官方文件建議「能用 `useState` 就用 `useState`」的原因之一。

### selector 每次都給新物件

```tsx
const { query } = useStore(store, (s) => ({ query: s.query }));   // 看起來人畜無害
```

```text
開發版，自寫 store，回傳新物件：執行 55 次，整頁空白
  The result of getSnapshot should be cached to avoid an infinite loop
  Maximum update depth exceeded. This can happen when a component repeatedly calls setState inside componentWill
正式版，自寫 store，回傳新物件：執行 55 次，整頁空白
  Minified React error #185; visit https://react.dev/errors/185 for the full message or use the non-minified dev
```

React 每次問「值變了嗎」，拿到的都是新物件，答案永遠是「變了」，於是重跑、再問、再重跑，直到超過上限丟出錯誤。[Ch 17](./17-effects.md) 的無限重連是同一個病：每次都是新的東西，拿去和上一次比。

這裡沒有任何狀態改變，元件一出現就壞，所以多半在開發時就會發現。比較危險的是藏在條件後面的，例如篩選不到資料時才 `return []`。Zustand 5 也一樣，實測同樣是 55 次。改法有兩種：

```tsx
const query = useStore(store, (s) => s.query);                        // 分開挑，每次只挑原本就在 store 裡的東西
const { query } = useZustandStore(useShallow((s) => ({ query: s.query })));  // 逐欄比較，相同就沿用上一個物件
```

`filter`、`map` 之類會產生新陣列的計算，不要寫在 selector 裡。挑出原始資料，在渲染時算，也就是 Ch 16 的第一個問題。

## 對比與取捨

先排除一個常見的誤會：Redux 和 context 不是同一類東西。context 決定「怎麼送到」，store 決定「放在哪裡、怎麼改、誰會被通知」。兩者常常一起用，像上面的 `UiContext`。

| 做法 | 更新的範圍 | 成本 | 適合 | 不適合 |
|---|---|---|---|---|
| props 往下傳 | 沿途每一層；`memo` 可以截斷 | 中間層要經手 | 三層以內、同一塊畫面 | 用的人散在各處 |
| 把元件當 `children` 傳 | state 所在的外殼 | 調整結構 | 中間層只是版面 | — |
| 一個 context | 所有讀它的元件 | 最低 | 語言、登入者、主題：很少變 | 每個按鍵都變，又有很多人讀 |
| 拆開的 context | 讀那一份的元件 | 要維持 `value` 穩定 | 變化頻率明顯不同的幾份 | 幾千個元件各要一小塊 |
| 外部 store＋selector | 答案變了的元件 | 多一個概念；撕裂要付代價 | 高頻、分散、要在 React 外面改 | 只有一兩個元件用 |
| Redux Toolkit | 同上 | 更多約定 | 多人維護、要能回答「這個值何時、為何變成這樣」 | 小型 app |
| 原子式（Jotai 等） | 依賴那個原子的元件 | 狀態拆得很細，要管理原子 | 很多獨立的小狀態、互相推導 | 需要整體快照時 |

後兩列沒有裝在本課的 lab 裡，依各自的官方文件整理，未實測。

排程板的決定是前四列的組合：資料、搜尋、選取各一個 context，加上往下傳布林值，不引進 store。會推翻這個決定的情況有兩種：選取要從 React 以外的地方改（例如地圖元件），或者需要「是不是我」的元件不再集中在一塊板子上。

伺服器的資料不在這張表裡。預約、會議室需要的是「多舊了、要不要重抓」，放進哪一種 store 都沒有這個概念，那是 [Ch 26](./26-server-state-cache.md) 的題目。

## 踩雷集錦

1. **照教學加 `memo`，沒量就收工**：元件如果讀了會變的 context，`memo` 形同虛設。加之前和加之後各數一次。
2. **Provider 的 `value` 寫成物件字面值**：寫法本身沒錯，要看 Provider 所在的元件會因為什麼重跑。只有這份 state 變才重跑，就沒問題；會跟著別的東西重跑，就會連累所有讀的人。
3. **便利的 `useEverything()`**：本章保留的 `useBoard()` 就是。它方便，但任何人把它用在格子裡，1440 就回來了。審查時看它出現在哪裡：出現一次的元件可以，列表裡的項目不行。
4. **為了省事，把 store 整包讀出來**：`const state = useStore(store, (s) => s)` 等於沒有 selector，任何欄位變了都重跑。
5. **在渲染裡直接讀 `store.get()`**：畫面剛好對過一次，之後 store 變了不會更新。渲染要用 hook 讀；`store.get()` 留給事件處理函式。
6. **context 讀到預設值**：最常見的是 Provider 放得比讀的人低，或者包在同一個元件的回傳值裡。也可能是[同一個套件裝了兩份](./05-modules.md)，`createContext` 跑了兩次，兩邊是不同的物件。

## 進階：再往深一層

### React Compiler 會自動修好嗎

[Ch 39](./39-react-compiler-memoization.md) 會試著把編譯器直接套在 v1 上。先透露結論：格子從 2880 次降到 1440 次，然後就停住了。編譯器能自動記住物件和元素，等於幫你到處加 `useMemo` 和 `memo`。它不會替你決定資料該分成幾份，`Slot` 讀了整包 context 的事實沒有變。架構的問題要由人來改。

### 選取的更新可以晚一點嗎

如果某個更新範圍很大又避不掉，還有另一條路：讓它可以中斷。把重的更新包進 Transition，輸入框先有反應，格子稍後再跟上，見 [Ch 28](./28-suspense-concurrency.md)。那是「做一樣多的事，但不擋路」，本章是「少做一點」。先試本章的，因為少做的事不會有中間狀態要處理。

外部 store 在這裡吃虧：它的更新一律是同步的，包進 `startTransition` 也不會變成可中斷。

### 別的框架怎麼做

用 signal 的框架把訂閱做到更細，元件函式根本不重跑，只更新讀了那個值的地方。[Ch 45](./45-choosing-a-framework.md) 用同樣的板子比過：React 不處理時一次換選執行 1501 個函式，`Row` 與 `Slot` 都處理好之後剩 5 個，和本章的「1／2／2」是同一筆帳。

## 動手練習

1. **弄壞它**。把 `ch18/app/src/Board.tsx` 的 `picked={…}` 改成把整個 `selection` 傳給每一列，`Row` 再自己比對。先寫下你預測的三個數字，再跑 `node ch18/slots.ts`。做完改回來。

   <details>
   <summary>參考解答</summary>

   換選一格是 1／60／2。`selection` 每次都是新物件，六十列的 `memo` 全部失效；`on` 仍是布林值，所以格子這一層還擋得住，只有兩格重跑。打字不受影響，因為 `selection` 沒變，是同一個物件。

   這說明 `memo` 要一層一層看。有一層的 props 不穩定，就只有那一層白做，不會整個失效。

   </details>

2. **預測再量**。產品要在標題列加一個「緊湊顯示」開關，會改變每一列的高度。有人提議放進 `DataContext`，理由是「反正每一列都讀它」。切換一次會跑幾個 `Row`、幾個 `Slot`？有沒有更便宜的做法？

   <details>
   <summary>參考解答</summary>

   `DataContext` 變了，六十列全部重跑，格子因為 props 沒變而跳過：1／60／0。次數不大，因為使用者一天切不了幾次，放進去不是效能問題。

   比較好的理由是它根本不必經過每一列：高度是樣式，在 `#board` 上加一個 `data-density="compact"`，用 CSS 決定列高，元件一個都不用跑。先問「這是資料還是樣式」，再問放哪個 context。

   </details>

3. **修好手寫的訂閱**。不用 `useSyncExternalStore`，只改 `ByHand` 的 effect，讓它最後不會停在錯的版本。改完之後還剩什麼問題？

   <details>
   <summary>參考解答</summary>

   訂閱之後立刻補讀一次：

   ```tsx
   useEffect(() => {
     const read = () => setV(store.get().version);
     read();                       // 補上「渲染之後、訂閱之前」漏掉的變動
     return store.subscribe(read);
   }, []);
   ```

   最後的結果會正確，但畫面**可能先出現一次**兩個版本混在一起的樣子，接著才修正。`useSyncExternalStore` 是在提交之前檢查，所以使用者看不到那一格。這段補讀的邏輯，舊版的狀態管理套件都各自寫過一遍；React 18 把它收成一個 hook，就不必每個人再寫一次。

   </details>

## 本章重點整理

- context 的值變了，讀它的元件全部重跑，不看它用了哪個欄位，`memo` 也擋不住。
- 拆 context 依「多常變、誰在讀」；拆完要確認每一份的 `value` 各自穩定。
- 大量元件各要一小塊時，先試著由上層算好、傳原始值下去，配合 `memo`。
- 外部 store 讓元件訂閱「答案」。讀它要用 `useSyncExternalStore`，selector 不要回傳新物件。
- 次數告訴你有沒有白做，時間告訴你值不值得改。

## 自我檢核

- [ ] 看到一個 Provider，能說出它的 `value` 在什麼情況下會換成新物件
- [ ] 能解釋「加了 `memo` 卻沒有變快」的兩種原因
- [ ] 能說明撕裂怎麼發生，以及 `useSyncExternalStore` 用什麼代價避免它
- [ ] 有人提議引進狀態管理套件時，能先問出兩個可能讓它變得沒必要的問題
- [ ] 能舉出一個不值得拆 context 的例子

## 延伸閱讀

- **[Passing Data Deeply with Context](https://react.dev/learn/passing-data-deeply-with-context)** — React 官方文件
  - **讀哪裡**：「Before you use context」與「Use cases for context」
  - **學到什麼**：用 context 之前該先試的兩件事，以及四種適合的用途
  - **前提知識**：會用 props
- **[useSyncExternalStore](https://react.dev/reference/react/useSyncExternalStore)** — React 官方文件
  - **讀哪裡**：「Caveats」四點，再看「Subscribing to a browser API」
  - **學到什麼**：store 在 Transition 期間改變時的正式說法；網路連線狀態也可以當成外部 store
  - **前提知識**：讀完本章
- **[What is tearing?](https://github.com/reactwg/react-18/discussions/69)** — Rick Hanlon，React 18 工作小組
  - **讀哪裡**：整篇，很短，有圖
  - **學到什麼**：同步渲染為什麼不會撕裂、可中斷的渲染為什麼會
  - **前提知識**：[Ch 14](./14-mini-react-hooks.md) 的可中斷渲染
- **[Zustand and React Context](https://tkdodo.eu/blog/zustand-and-react-context)** — Dominik Dorfmeister（TanStack Query 維護者）
  - **讀哪裡**：整篇
  - **學到什麼**：為什麼要把 store 放進 context，以及模組層級的 store 在初始化與測試上的麻煩
  - **前提知識**：看過本章的 `UiContext`
- **[When should I use Redux?](https://redux.js.org/faq/general)** — Redux 官方文件
  - **讀哪裡**：「When should I use Redux?」那一節
  - **學到什麼**：維護者自己列出的適用條件，包括一句勸你先別用的話
  - **前提知識**：讀完本章的比較表

`memo`、context 這兩個機制，到目前為止都是從外面量出來的。要確定自己真的懂，最好的方法是自己寫一次：回到 Ch 14 那 246 行的迷你版，把它們加進去。

→ [練習 C — 替迷你 React 加上 context 與 memo](./practice-c-extend-mini-react.md)
