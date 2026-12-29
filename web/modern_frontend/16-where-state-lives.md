# Ch 16 — 狀態放哪裡

> **目標**：拿到一份資料，能依序問五個問題，決定它該不該存、存在哪一層，並在審查時認出「同一件事存了兩份」。

> **環境**：`lab/ch16/`、React 與 react-dom 19.3.1（正式版）、Chromium 161。毫秒數每次不同，其餘輸出可以重現。

## 為什麼需要這個？

在排程板 v1 的搜尋框打一個「9」：

```bash
node ch16/state.ts
```

```text
v1：Board 執行 2 次；框裡「9」，列出 60 間 → 框裡「9」，列出 6 間
```

會議室有 60 間，名字含 9 的有 6 間。框裡已經是「9」，那一格畫面卻還列著 60 間，下一格才對。慢一拍，而且 `Board` 多跑了一次。這是 FE-02。

程式沒有寫錯邏輯。它只是把**算得出來的東西另外存了一份**，兩份之間就有了時間差。

前端的 bug 有很大一部分長這樣：標題和格子對不上、表單裡是上一筆的內容、明明還沒送出卻顯示「訂好了」。它們看起來各不相干，追到底都是同一個問題：這份 state 該不該存在？如果該，它應該住在哪裡？

## 先建立直覺

你需要同事的電話，有兩種做法：

- **抄一份**在自己的便條紙上。拿起來就能打，但同事換號碼時，便條紙不會知道。
- **記住「查公司通訊錄」**。每次多一個動作，看到的永遠是現在的號碼。

```
抄一份                          記住去哪裡查
通訊錄  0912 → 0987             通訊錄  0912 → 0987
便條紙  0912    ← 沒人通知它      「分機表第三行」 → 0987
```

抄寫本身沒有錯。錯在抄了以後，**沒有人負責更新它**。如果每一處便條都要記得更新，總有一天會漏掉一張。

React 的 state 就是便條紙。每多寫一個 `useState`，就多一份要有人負責的資料。所以第一個問題永遠是：這張便條可以不寫嗎？

類比失準的地方：有時候你**就是要**當時的那份。簽約時的報價單不該跟著牌價變動。這種情況要刻意為之，並在名字上講清楚。

## 核心：五個問題，照順序問

```
這份資料……
 1. 能從別的 props 或 state 算出來嗎？ ─ 能 ─▶ 不要存，渲染時算
 │ 不能
 2. 重新整理、上一頁、傳給別人時，該留著嗎？ ─ 該 ─▶ 放網址
 │ 不該
 3. 真正的主人是伺服器嗎？ ─ 是 ─▶ 手上是一份會過期的副本，交給資料層管
 │ 不是
 4. 哪些元件要用？ ─ 只有一個 ─▶ 放在那個元件
 │ 好幾個 ─▶ 放在它們最近的共同父元件
 5. 多常變？ ─ 每個按鍵都變，用的人又很分散 ─▶ 考慮 context 拆分或外部 store
```

順序有意義。先問能不能刪，因為刪掉的 state 不會出錯。最後才問工具，因為前四題常常已經給出答案。很多團隊的討論從第五題開始：「我們要用 Redux 還是 Zustand？」等前四題問完，剩下需要工具的多半沒幾份。

### 拿 v1 來盤點

`ch16/inventory.ts` 從原始碼列出每一份 state：

```text
BoardContext.tsx：rooms、query、selection
BookingForm.tsx：room、title、start、end、bookedFor、message
ReportButton.tsx：text
useBookings.ts：bookings
useDate.ts：（直接回傳）
useVisibleRooms.ts：visible
共 13 份
```

逐份套用五個問題：

| state | 停在第幾題 | 判斷 |
|---|---|---|
| `visible` | 1 | 由 `rooms` 與 `query` 算得出來，刪掉。本章修 |
| `text`（報表內容） | 1 | 由 `rooms` 與 `bookings` 算得出來，見下文 |
| 日期 | 2 | 重整要留著，也該能分享。FE-07，[Ch 27](./27-routing.md) 實作 |
| `rooms`、`bookings` | 3 | 伺服器擁有。[Ch 26](./26-server-state-cache.md) |
| 表單五個欄位、`message` | 4 | 只有表單用，留在 `BookingForm`；怎麼組織見後面 |
| `query`、`selection` | 4 | 兩個以上的元件要用，放共同父元件，現在的位置正確 |
| `query` | 5 | 每個按鍵都變，卻和很少變的資料放在同一個 context。FE-04，[Ch 18](./18-context-external-store.md) |

13 份裡，兩份該刪，一份該搬進網址，兩份該交給資料層。真正屬於 React 元件的是剩下的八份。

還有一份**不在表上**：「這天由我訂的」清單裡的備註。它沒有 state，只存在輸入框的 DOM 裡。漏掉的狀態和多出來的狀態一樣會出錯，後面會處理它。

## 第一題：算得出來，就不要存

v1 的寫法：

```ts
const [visible, setVisible] = useState<Room[]>(rooms);
useEffect(() => {
  setVisible(rooms.filter((r) => r.name.toLowerCase().includes(query.trim().toLowerCase())));
}, [rooms, query]);
return visible;
```

照 [Ch 15](./15-render-and-commit.md) 的規則走一遍：`query` 改變，渲染一次，這時 `visible` 還是舊的；提交；effect 執行，`setVisible` 再觸發一次渲染。第一次提交的畫面就是「框裡 9、列出 60 間」。它有時會被畫出來，有時來不及畫，取決於瀏覽器的時機。

修正是把它刪掉（`ch16/app/src/useVisibleRooms.ts`）：

```ts
export function useVisibleRooms(rooms: Room[], query: string): Room[] {
  const wanted = query.trim().toLowerCase();
  return rooms.filter((r) => r.name.toLowerCase().includes(wanted));
}
```

渲染時直接算。`query` 是新的，結果就一定是新的，中間沒有縫隙可以放舊資料。

```text
ch16：Board 執行 1 次；框裡「9」，列出 6 間
```

```bash
node tools/repro.ts FE-02 --overlay ch16/app --expect-fixed
```

```text
FE-02 沒有重現  搜尋結果晚一拍：同一次輸入，Board 多算一次
      輸入 1 個字，Board 執行 1 次
0/1 條重現
```

這個函式現在沒有用到任何 hook，照慣例可以改名成 `visibleRooms`。保留名字是為了讓呼叫的檔案不必一起改。

### 「可是每次都重算很浪費」

先量：

```text
篩選 60 間：不到 0.01 ms（201 次的中位數）
篩選 10000 間：約 0.5 ms（201 次的中位數）
```

六十間的篩選，比多渲染一次 `Board` 便宜得多。官方文件的建議是：除非在處理上千個物件，計算通常不貴；加總起來到 1 毫秒以上，再考慮記住結果。真的需要時用 `useMemo`，它是快取，不是第二份 state：依賴變了，**同一次渲染**裡就重算，沒有慢一拍的問題。[Ch 39](./39-react-compiler-memoization.md) 會談什麼時候值得。

### 同一種錯，v1 還有一處

報表按鈕存的是「按下那一刻算好的文字」。按下報表，再按「後一天」：

```text
報表：12/2「Taipei 13%、Tokyo 8%、Seoul 0%」→ 換到 12/3「Taipei 13%、Tokyo 8%、Seoul 0%」→ 再按一次「Taipei 8%、Tokyo 17%、Seoul 0%」
```

標題寫著 12 月 3 日，底下的使用率是 12 月 2 日的，報表上又沒有寫日期。這不在 13 條已知問題裡，是盤點時發現的。

這裡有兩種合理的意圖。如果報表該跟著畫面走，state 就只存「有沒有打開」，內容在渲染時算。如果報表是「當時的快照」，可以存，但**要連同日期一起存、一起顯示**。v1 兩種都不是，所以讀的人會誤會。審查時不必急著說「不該存」，先問：這份副本是故意的嗎？使用者看得出它是哪一刻的嗎？

## 重複：存 id，不要存整個物件

使用者在清單點了一筆預約，旁邊要顯示細節。這裡同時用兩種方式記住選取：

```tsx
onClick={() => { setCopy(b); setPickedId(b.id); }}
// …
const picked = bookings.find((b) => b.id === pickedId);   // 每次渲染從清單裡找
```

接著志明在別處改了這筆預約的時間，然後又取消：

```text
選取後：存物件「專案週報 15:00–16:00」，存 id「專案週報 15:00–16:00」
志明改到 17:00：存物件「專案週報 15:00–16:00」，存 id「專案週報 17:00–18:00」
志明取消了：存物件「專案週報 15:00–16:00」，存 id「沒有選取」
```

存物件的那一份，和清單裡的是**同一個物件的舊版本**。資料重新抓回來是一批新物件，選取仍抓著舊的。怡君照著它去通知與會者，就通知錯了時間；預約明明取消了，細節還好端端顯示著。

存 id 的那一份只記「我選了誰」，長相永遠去清單裡查。查不到就是沒有，不必另外寫「資料消失時清掉選取」。

v1 的 `selection` 是 `{ room, start }`，沒有複製任何會變的資料，這一點做對了。

### 矛盾：兩份 state 說不同的事

v1 的表單還有一個小毛病。訂好 Seoul 16:00，接著點 17:00 準備訂下一筆：

```text
v1 的訊息「訂好了」；reducer 版的訊息「」
```

表單裡是還沒送出的 17:00，下面寫著「訂好了」。使用者很可能就走了。`message` 和欄位是兩份獨立的 state，改欄位的每一條路都要記得清掉訊息，v1 一條都沒寫。

[Ch 7](./07-narrowing.md) 用可辨識聯集讓互相矛盾的狀態寫不出來。下面的 reducer 會用上它。

## 第四題：住在哪一層

兩個元件要用同一份資料，就把它提到最近的共同父元件，用 props 傳下去，修改的函式也一起傳。這叫**狀態提升**。反過來，只有一個元件在用的，就該**下放**到那個元件裡。

提升太高有兩種代價。一是更新範圍變大：Ch 15 量過，state 所在的元件一更新，底下預設全部跟著跑。二是閱讀成本：最上層堆了三十個 state，沒有人說得出哪些還有用。

決定位置時還有一個常被忽略的面向：**它要活多久**。`Lifetime.tsx` 把同一句備註放在五個地方，然後做四件事：

```text
事件｜只在 DOM｜那一列的 state｜父元件的 state｜網址｜localStorage
重新渲染｜在｜在｜在｜在｜在
離開畫面再回來｜—｜—｜在｜在｜在
重新整理｜—｜—｜—｜在｜在
把網址傳給同事｜—｜—｜—｜在｜—
```

React 的 state 跟著元件活。元件離開畫面，state 就丟掉，再回來是全新的一份。所以「元件收合再打開，內容就不見了」不需要除錯，它放的位置就決定了這個結果。

把表倒過來用：先決定**哪些事情發生之後它應該還在**，再選位置。

- 搜尋字串：重整後不見，多半沒關係。放父元件。
- 日期：重整要在，同事打開連結要看到同一天。只有網址那一欄全部符合。
- 深色模式：重整要在，但不該因為點了同事的連結就換掉。`localStorage`。

### 那些備註該放哪裡

Ch 15 修好 key 之後，備註不會再貼錯人，但換一天再回來就消失了。查表：「只在 DOM」那一欄。使用者期待它換天之後還在，最少要放到 `MyList` 之上、換日期時不會離開畫面的地方，並用預約的 id 當鍵：`Record<number, string>`。

可是再問一次第三題：使用者會期待明天打開還在嗎？換一台電腦呢？若答案是會，它的主人就是伺服器，前端怎麼放都只是暫時的。這是產品問題，寫程式之前要先問清楚。在那之前，不值得花力氣把它搬到某個中間位置。

## 用 props 當初始值

編輯表單常這樣寫：

```tsx
function Fields({ item }: { item: Item }) {
  const [title, setTitle] = useState(item.title);
```

`useState` 的參數只在**第一次**渲染時使用。使用者先打開「客戶簡報」（替 Kevin 訂的），再切到「週會」（替自己訂的）。四種寫法的結果：

```text
只給初始值：存檔會送出 #1 客戶簡報／替 Kevin；Fields 執行 1 次
用 effect 同步：存檔會送出 #1 週會／替 Kevin；Fields 執行 2 次
渲染時比對：存檔會送出 #1 週會／替 （自己）；Fields 執行 2 次
換 key：存檔會送出 #1 週會／替 （自己）；Fields 執行 1 次
```

**只給初始值**：`item.id` 來自 props，是新的；欄位來自 state，是舊的。按下儲存，會把「客戶簡報」寫進編號 1 的週會。這種 bug 會弄壞資料，而且畫面上看不出異狀。

**用 effect 同步**：`item` 變了就 `setTitle(item.title)`。實驗裡故意漏了 `bookedFor`，於是週會變成替 Kevin 訂的。欄位每加一個，就要記得多寫一行，沒有任何工具會提醒你。它也多渲染一次，中間那次畫的是舊內容。

**渲染時比對**：記住上一次的 `item`，在元件本體裡發現不同就馬上設定。React 會丟掉這次的結果立刻重跑，孩子還沒執行，畫面也不會出現中間狀態。官方文件列出這個做法，同時說它很少用得到，會讓資料流難懂。

**換 key**：`<Fields key={item.id} item={item} />`。React 認定換了一個人，整個重建，全部欄位從初始值開始，不可能漏。[Ch 13](./13-mini-react-reconciliation.md) 解釋過原理。這是預設的選擇。

如果真的只想要初始值，把 prop 取名 `initialTitle` 或 `defaultValue`，讓讀的人知道後續的變化會被忽略。

## `useReducer`：把「怎麼變」集中起來

v1 的表單有六個 `useState`。一次「選時段」要改三個欄位；「送出成功」要清主旨、設訊息；而前面看到，它們之間的約定沒有寫在任何地方。

reducer 把所有變化收進一個函式：收下目前的狀態和「發生了什麼」，回傳新的狀態。

```ts
type Form = Fields & { status: { is: "editing" } | { is: "sending" } | { is: "done" } | { is: "failed"; code: string } };

export function reduce(form: Form, action: Action): Form {
  if (form.status.is === "sending" && action.type !== "succeeded" && action.type !== "failed") return form; // 送出中，內容不准變
  switch (action.type) {
    case "picked":
      return { ...form, room: action.room, start: action.start, end: plus(action.start, 60), status: { is: "editing" } };
    // typed、submitted、succeeded、failed……
  }
}
```

（節錄自 `ch16/src/rules.ts`。）元件那邊只負責回報：

```tsx
const [form, dispatch] = useReducer(reduce, empty);
// …
onClick={() => dispatch({ type: "picked", room: "seoul", start })}
```

> **語法速讀**：`dispatch` 送出的物件叫 action，用 `type` 說明發生了什麼事。TypeScript 靠 `type` 窄化，在 `case "picked"` 裡就知道有 `room` 和 `start`。

和六個 `useState` 相比，有三個實際的差別。

**訊息不會和內容矛盾**。只要動到內容，`status` 就回到 `editing`，寫在規則裡，不靠每個處理函式記得。

**規則可以單獨測試**。`rules.ts` 沒有匯入 React，在 Node 裡直接跑：

```bash
node ch16/reducer.ts
```

```text
通過  選時段會帶進三個欄位：seoul 16:00–17:00「」editing
通過  改開始時間，長度不變：seoul 14:30–16:30「」editing
通過  訂好之後選別的時段，不再說訂好了：seoul 17:00–18:00「」editing
通過  送出中改不了內容，失敗後內容還在：seoul 16:00–17:00「」failed
4/4 通過
```

**action 是一份事件紀錄**。出錯時把 action 印出來，就知道使用者做了什麼、哪一步之後狀態不對。六個 `setX` 分散在各處，看不出順序。

代價是程式變長，讀的人要在元件和 reducer 之間來回。下面幾種跡象出現兩個以上時才划算：一個動作要改好幾份 state；有「這時候不准改」的規則；同樣的更新在好幾個處理函式裡重複；或者狀態錯誤已經修過不只一次。兩個互不相干的開關，用 `useState` 就好。

這裡的 `Form.tsx` 是對照用的範例，沒有放進 overlay。排程板表單的正式改寫在 [Ch 21](./21-forms.md)，那裡會用 React 提供的表單功能處理「送出中」與錯誤。

## 對比與取捨

| 放在哪裡 | 誰看得到 | 何時消失 | 代價 | 排程板的例子 |
|---|---|---|---|---|
| 不存，渲染時算 | 算的人 | 不會過期 | 每次重算，多半可以忽略 | 篩選後的會議室 |
| 元件的 state | 自己與子孫 | 離開畫面 | 最低 | 表單的主旨 |
| 共同父元件 | 底下所有人 | 父元件離開畫面 | 更新範圍變大、props 要往下傳 | 搜尋字串 |
| 網址 | 拿到連結的人 | 換網址 | 全是字串，要驗證；會進瀏覽紀錄 | 日期 |
| `localStorage` | 同一瀏覽器的同網站 | 清除資料 | 同步讀寫；多分頁會不一致；舊格式要處理 | 深色模式 |
| 伺服器 | 有權限的人 | 被刪除 | 網路、失敗、過期 | 預約 |
| `useRef` | 自己 | 離開畫面 | 改了不會更新畫面 | 計時器編號 |

## 踩雷集錦

1. **`useState` 加 `useEffect` 互相同步**：看到「`useEffect` 裡只有一個 `setX`，而且依賴是別的 state 或 props」，先假設 `x` 可以刪掉。這是本章最值得記的審查特徵。
2. **把篩選後的陣列、總數、是否為空都存起來**：`isEmpty`、`count`、`filtered` 三份 state，其實只有一份資料。多一份，就多一種對不上的方式。
3. **`setX` 進網址又進 state**：網址是一份，state 又一份，按上一頁時網址變了、state 沒變。選一個當主人，另一個用算的。
4. **把伺服器資料複製進全域 store**：抓回來就塞進 store，之後沒有人知道它是幾分鐘前的。伺服器資料需要的是「多舊了、要不要重抓」，一般的 store 沒有這個概念。
5. **為了少傳兩層 props 就把 state 提到最上層**：先試著把元件當 `children` 傳進去，中間那幾層就不用經手（Ch 15 的外殼寫法）。
6. **在 reducer 裡發請求或讀時間**：reducer 必須是純函式，StrictMode 會叫它兩次。請求放在事件處理函式，結果回來再 `dispatch`。

## 進階：再往深一層

### 缺少的狀態也是錯

本章大半在刪 state，但 FE-13 剛好相反。按「後一天」後，標題是新的、格子是舊的，原因是 `bookings` 沒有記下**它屬於哪一天**。只要存成 `{ date, rows }`，渲染時比較 `loaded.date === date`，就能算出「還在讀取」，不需要再加一個 `loading`。

所以原則要說完整：**存最少的、足以算出一切的資料**。太多會矛盾，太少會說不清楚。資料庫設計的正規化是同一個想法。

### 選取要不要包含日期

```text
12/2 選了 16:00，換到 12/3 才送出，訂到 2026-12-03 16:00
```

v1 的選取只有會議室與時間，日期另外拿。使用者先在 12 月 2 日點了 16:00，換到 12 月 3 日再送出，訂到的是 12 月 3 日。這可能是貼心的功能（同一時段，換一天看看），也可能是一筆訂錯的會議。表單上沒有寫日期，使用者無從確認。

資料形狀在替產品做決定。`{ room, start }` 的意思是「時段的樣板」，`{ date, room, start }` 的意思是「某一天的某一格」。兩個都說得通，但要是有意識選的，並讓畫面說明白。

### 什麼時候可以故意存副本

編輯中的草稿就是一份副本：使用者正在改的主旨，不該被背景更新覆蓋。這時副本是目的，要補上兩件事：從哪一版開始改的（`version`），以及儲存時若版本已經不同該怎麼辦。[Ch 25](./25-async-race-conditions.md) 會用後端的 `E-4120` 處理它。

## 動手練習

1. **修好報表**。假設產品決定「報表跟著畫面走」。改寫 `ReportButton`，並說明多了什麼成本。

   <details>
   <summary>參考解答</summary>

   ```tsx
   const [open, setOpen] = useState(false);
   return (
     <div className="report">
       <button id="report" type="button" onClick={() => setOpen(true)}>使用率報表</button>
       {open && <pre id="report-text">{buildReport(rooms, bookings)}</pre>}
     </div>
   );
   ```

   報表打開期間，每次渲染都會重算，而 `ReportButton` 會因為 context 裡的任何變動重跑，包括搜尋框打字。三間會議室感覺不到；若算起來很慢，再用 `useMemo`，依賴 `rooms` 與 `bookings`。

   另一個後果：讀取新的一天期間，`bookings` 還是舊的（FE-13），報表也會短暫是舊的。它們是同一個根因，修資料層時一起解決。

   </details>

2. **套用五個問題**。產品要加「只看有視訊設備的會議室」勾選框、「每間今天剩幾小時」、「我常用的三間置頂」。各放哪裡？

   <details>
   <summary>參考解答</summary>

   - 勾選框：第二題要問產品，「把篩選結果傳給同事」是不是需求。是就放網址；不是就和 `query` 放一起。
   - 剩幾小時：第一題就停了，由 `bookings` 算出來。
   - 常用三間：若是使用者自己釘選的，主人是伺服器，這樣換電腦還在；暫時可以先放 `localStorage`，但要說好這是暫時的。若是依使用次數自動排的，又回到第一題，由歷史資料算出來，只是該由誰算要和後端討論。

   </details>

3. **找出多餘的 state**。這段程式有幾份可以刪？

   ```tsx
   const [bookings, setBookings] = useState<Booking[]>([]);
   const [mine, setMine] = useState<Booking[]>([]);
   const [editing, setEditing] = useState<Booking | null>(null);
   const [isEditing, setIsEditing] = useState(false);
   const [draftTitle, setDraftTitle] = useState("");
   ```

   <details>
   <summary>參考解答</summary>

   兩份可以刪，一份要改。`mine` 由 `bookings` 篩選得到。`isEditing` 就是 `editing !== null`。`editing` 改成存 id，再從 `bookings` 找。

   `draftTitle` 要留。它是使用者正在打的內容，算不出來。它的位置倒是可以下放：放進編輯表單元件，並給表單 `key={editingId}`，換一筆就自動重設。

   </details>

## 本章重點整理

- 依序問：算得出來嗎、網址該知道嗎、伺服器擁有嗎、誰要用、多常變。前四題決定大部分的答案。
- 算得出來就在渲染時算。存起來再用 effect 同步，一定有一次渲染是舊的。
- 選取存 id，細節去清單裡查，資料更新或消失時自然正確。
- state 的壽命等於元件在畫面上的時間；先決定它該活過哪些事件，再選位置。
- 一個動作牽動好幾份 state，或有「這時不准改」的規則時，用 reducer 把規則集中，並單獨測試。

## 自我檢核

- [ ] 能把手上專案的 state 列成一張表，並標出停在第幾題
- [ ] 看到 `useEffect` 裡只有 `setX`，能判斷 `x` 該刪掉、換 key，還是真的需要
- [ ] 能說明 `useState(props.x)` 會在什麼時候把資料存到錯的地方
- [ ] 能替一份資料說出「重整、收合、分享」之後該不該還在，並據此選位置
- [ ] 能舉出一個不值得用 `useReducer` 的例子

## 延伸閱讀

- **[Choosing the State Structure](https://react.dev/learn/choosing-the-state-structure)** — React 官方文件
  - **讀哪裡**：「Principles for structuring state」的五條原則，再挑「Avoid duplication in state」細讀
  - **學到什麼**：和本章同一組觀念的官方整理，每條都有可以改的範例
  - **前提知識**：讀完本章
- **[Sharing State Between Components](https://react.dev/learn/sharing-state-between-components)** — React 官方文件
  - **讀哪裡**：「Lifting state up by example」與「A single source of truth for each state」
  - **學到什麼**：狀態提升的三個步驟，以及受控與非受控的定義，[Ch 20](./20-component-design.md) 會再用到
  - **前提知識**：會用 props 與 `useState`
- **[Extracting State Logic into a Reducer](https://react.dev/learn/extracting-state-logic-into-a-reducer)** — React 官方文件
  - **讀哪裡**：「Comparing useState and useReducer」與「Writing reducers well」
  - **學到什麼**：兩者各自的好處與壞處，寫得很平衡
  - **前提知識**：看過本章的 `reduce`
- **[Reacting to Input with State](https://react.dev/learn/reacting-to-input-with-state)** — React 官方文件
  - **讀哪裡**：「Thinking about UI declaratively」的五個步驟
  - **學到什麼**：先列出畫面有哪幾種樣子，再決定要存什麼，適合拿來和設計師一起做
  - **前提知識**：讀完本章

刪掉 `useVisibleRooms` 裡的 effect 之後，v1 還剩下幾個。有的該留，有的寫得不完整，其中一個正在悄悄累積連線。

→ [Ch 17 — Effect：和外部世界同步](./17-effects.md)
