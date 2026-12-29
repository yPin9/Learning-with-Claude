# Ch 17 — Effect：和外部世界同步

> **目標**：能判斷一段程式該不該寫成 effect；該寫時，寫得出成對的開始與停止，並看出依賴陣列有沒有說謊。

> **環境**：`lab/ch17/`、React 與 react-dom 19.3.1、oxlint 1.99.0、Chromium 161。除了 StrictMode 那一段，都用正式版。

## 為什麼需要這個？

排程板 v1 有一個 FE-09，回報寫著「開一整天之後變得很慢」。把它量清楚：

```bash
node ch17/connections.ts
```

```text
v1：換 4 天後，連線 5 條，總共開過 5 次；有人改一筆，重抓 5 次（12-02、12-03、12-04、12-05、12-06）
  再換 2 天，停在「12月8日週二」，1.5 秒後伺服器沒有收到這一天的請求
  這時送出預約，伺服器收到 0 次；第二個分頁 2 秒內打不開
```

第一行是累積：每換一天就多一條連線，別人改一筆預約，這一個畫面就送出五個請求。

第二行嚴重得多。換到第六天，**請求根本沒有送出去**。畫面標題是 12 月 8 日，格子永遠不會更新，送出預約也石沉大海，連另開分頁都打不開，而且沒有錯誤訊息。瀏覽器用 HTTP/1.1 時，對同一個網站最多同時開 6 條連線，全被忘記關掉的即時連線佔滿了。[MDN 的 EventSource 頁](https://developer.mozilla.org/en-US/docs/Web/API/EventSource)特別警告過這個上限；改用 HTTP/2 時通常是 100，會晚一點才爆。

「變慢」是使用者的說法，實際上是停擺。原因在這幾行：

```ts
export function useLive(date: string, onChange: () => void): void {
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.addEventListener("change", onChange);
  }, [date, onChange]);
}
```

> **語法速讀**：`EventSource` 是瀏覽器內建的物件，連上一個網址後保持不斷線，伺服器隨時可以推事件過來。[Ch 30](./30-realtime-updates.md) 會細講。

它開了，沒有關。

## 先建立直覺

想像訂牛奶，每天早上送到家門口：

- 搬進來時，用**現在的地址**訂一份。
- 搬家時，先把舊地址的退掉，再用新地址訂。
- 不喝了，就退訂。

```
 地址 A              地址 B                 離開
 ─ 訂 A ──────┬─ 退 A ─ 訂 B ──────┬─ 退 B
              └ 地址變了             └ 不再需要
```

effect 就是這份訂購單。內容是「怎麼訂」，回傳的清理函式是「怎麼退」，依賴陣列是**單子上寫了哪些資料**。資料變了，單子就過期，要退掉重訂。

v1 的情況是搬了五次家，每次都新訂一份，從來沒退。現在有五戶門口每天早上收到牛奶。

類比失準的地方：你不必自己判斷「現在是搬家還是第一次訂」。只要寫好訂和退，React 會在該做的時候各呼叫一次。想著「掛載時做什麼、更新時做什麼、卸載時做什麼」反而容易寫錯，一次只想一輪開始與停止就好。

## 核心：effect 是同步，成對出現

渲染必須是純的計算（[Ch 15](./15-render-and-commit.md)），可是程式總得碰外面的東西：連線、計時器、`document.title`、第三方地圖。effect 就是合法的出口，它讓**某個外部系統的狀態，跟上目前的 props 與 state**。

判斷要不要用，先回答一個問題：**外部系統是誰？** 說不出來，多半不需要 effect。

每一種開始，都有對應的停止：

| 開始 | 停止 |
|---|---|
| `new EventSource(url)`、`new WebSocket(url)` | `.close()` |
| `addEventListener(type, fn)` | `removeEventListener(type, fn)`，要同一個 `fn` |
| `setInterval`、`setTimeout` | `clearInterval`、`clearTimeout` |
| `new ResizeObserver(fn)` 再 `observe` | `.disconnect()` |
| `fetch(url, { signal })` | `controller.abort()`（[Ch 25](./25-async-race-conditions.md)） |
| 建立第三方元件（地圖、圖表） | 它自己的銷毀方法 |
| 設定 `document.title` | 通常不用，下一次會蓋掉 |

寫 effect 時先寫 `return`，再寫中間的內容，最不容易忘。

### 第一步：補上清理

```ts
useEffect(() => {
  const source = new EventSource("/api/events");
  source.addEventListener("change", onChange);
  return () => source.close();
}, [date, onChange]);
```

```text
補上清理：換 4 天後，連線 1 條，總共開過 5 次；有人改一筆，重抓 1 次（12-06）
  再換 2 天，停在「12月8日週二」，1.5 秒後伺服器收到了這一天的請求
```

累積和停擺都好了。[Ch 14](./14-mini-react-hooks.md) 看過順序：先執行舊的清理，再執行新的 effect。

但「總共開過 5 次」還是怪。後端的 `/api/events` 沒有日期參數，它推送的是全部的變動，換日期根本不需要重連。每次斷線到重新連上之間有一小段空窗，這時別人改了預約，這個畫面就收不到。

## 依賴陣列是描述，不是開關

為什麼換日期會重連？直覺是「因為依賴裡寫了 `date`」，於是想把它刪掉。先看刪掉的後果。`Listen.tsx` 用三種方式寫同一個訂閱，父元件每次渲染都傳一個新的 `onChange` 進來：

```bash
node ch17/effects.ts
```

```text
依賴寫 []：開過 1 次連線，畫面是「12/3 tokyo」，執行「重抓 12/2」
依賴寫 [onChange]：開過 7 次連線，畫面是「12/3 tokyo」，執行「重抓 12/3」
useEffectEvent：開過 1 次連線，畫面是「12/3 tokyo」，執行「重抓 12/3」
```

**寫 `[]`**：連線只開一次，但畫面在 12 月 3 日時，執行的是「重抓 12/2」。effect 只在第一次提交後執行，它抓住的 `onChange` 是第一次渲染建立的，裡面的日期永遠是 12 月 2 日。這是 [Ch 4](./04-modern-javascript.md) 的過期閉包，當時的兩個問題在這裡都有答案：它是**哪一次建立的**？第一次渲染。**誰把它留到現在**？那條一直沒關的連線。

**寫 `[onChange]`**：值是對的，但打五個字、換一天，總共重連七次。父元件每次渲染都建立新函式，新函式就是新的依賴。

兩種都不好，因為問題出在 effect 的內容，改陣列沒有用。依賴陣列的規則是：**effect 裡用到的每一個會隨渲染改變的值，都要列出來**。它描述程式用了什麼，沒有選擇的餘地。官方文件的說法很直接：你不能「選擇」依賴；想改依賴，先改程式。

漏寫也不會讓 effect 變成「只在你想要的時候執行」，只會讓它拿著舊資料執行。

### v1 的過期閉包真的會弄錯畫面

v1 沒有關掉的舊連線，每一條都抓著自己那天的 `reload`。假設怡君換到 12 月 3 日，而 12 月 2 日的回應比較慢，這時有人改了任何一筆預約：

```text
v1：標題「12月3日週四」，格子「供應商來訪（淑芬）、專案週報」
ch17/app：標題「12月3日週四」，格子「週會、客戶簡報（Kevin）」
```

兩條連線都收到通知，各抓各的日期，慢的那個最後到，把 12 月 2 日的預約蓋上來。怡君**什麼都沒按**，畫面就自己變錯。少一行清理，後果可以離原因這麼遠。

## `useEffectEvent`：只想拿最新的值

這個 effect 裡其實混了兩件事：

- **連線**，應該跟著某些值重做。這裡沒有任何值需要它重做。
- **收到通知時呼叫 `onChange`**，要最新的那一個，但 `onChange` 換了不代表要重連。

`useEffectEvent`（React 19.2 加入）把第二件事拆出來：

```ts
export function useLive(_date: string, onChange: () => void): void {
  const changed = useEffectEvent(onChange); // 呼叫時才去拿最新的 onChange
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.addEventListener("change", () => changed());
    return () => source.close();
  }, []);
}
```

`changed` 每次被呼叫時，執行的是最近一次提交的 `onChange`。它不算依賴，所以這裡的 `[]` 是誠實的：剩下的內容真的沒有用到會變的值。

```text
ch17/app：換 4 天後，連線 1 條，總共開過 1 次；有人改一筆，重抓 1 次（12-06）
  再換 2 天，停在「12月8日週二」，1.5 秒後伺服器收到了這一天的請求
```

這是 `ch17/app/src/useLive.ts`。參數 `date` 留著沒用，為的是呼叫端不必改，名字前面的底線表示刻意不用。

```bash
node tools/repro.ts FE-09 --overlay ch17/app --expect-fixed
```

```text
FE-09 沒有重現  每換一天就多一條即時連線
      換 4 天後，伺服器上有 1 條連線
0/1 條重現
```

三條限制要記得：只能在 effect（或另一個 effect event）裡呼叫；不能傳給別的元件或 hook；**不能拿來消除你不想看到的依賴警告**。判斷方法是問：這個值變了，外部系統需要重新同步嗎？需要，就是依賴，例如聊天室的房間編號。不需要，只是事件發生時順便讀一下，才放進 effect event。

這個檔案還沒完成：斷線期間漏掉的變動怎麼補、重連要不要錯開時間、好幾個分頁怎麼共用一條，都留給 Ch 30。

## 每次都是新物件：停不下來的連線

依賴用 `Object.is` 比較，所以在渲染裡新建的物件、陣列、函式，每次都算「變了」：

```tsx
const options = { path };                          // 每次渲染都是新物件
useEffect(() => {
  const source = new EventSource(options.path);
  source.addEventListener("open", () => setOpened((n) => n + 1));   // 連上就更新 state
  return () => source.close();
}, [options]);
```

```text
依賴物件：開了 超過 20 次連線
依賴字串：開了 1 次連線
```

（觀察一秒。）連上會更新 state，更新會渲染，渲染產生新物件，依賴變了，斷線重連，又連上。瀏覽器忙碌，伺服器收到一連串連線，而程式碼每一行看起來都正常。

解法依序考慮：

1. **依賴原始值**：把 `[options]` 改成 `[path]`，在 effect 裡面才組出物件。字串比的是內容。
2. **搬到元件外面**：不會變的設定，本來就不該在渲染裡建立。
3. **`useMemo`／`useCallback`**：前兩招不適用時才用。v1 的 `reload` 包了 `useCallback`，就是因為它會進依賴陣列。

審查時看到依賴陣列裡有物件或函式，往上找它在哪裡建立。

## 你可能不需要 effect

看過寫得好的 effect，再看更常見的情況：根本不該寫。官方文件有[一整頁](https://react.dev/learn/you-might-not-need-an-effect)，整理成六種：

| 想做的事 | 常見的 effect 寫法 | 改成 |
|---|---|---|
| 由 props 或 state 算出新值 | `setVisible(filter(…))` | 渲染時算（[Ch 16](./16-where-state-lives.md)，FE-02） |
| 記住昂貴的計算 | 算完存進 state | `useMemo`，先量再用 |
| 換一筆資料就重設 | `setTitle(item.title)` | `key={item.id}` |
| 使用者做了某件事 | 設一個旗標，effect 看到就送出 | 寫在事件處理函式 |
| A 變了改 B，B 變了改 C | 一串 effect | 在事件裡一次算完，或用 reducer |
| 通知父元件「我變了」 | effect 裡呼叫 `onChange(value)` | 在同一個事件裡一起呼叫；或把 state 提升 |

前三種上一章處理過。後面兩種各量一次。

### 送出寫在 effect 裡

```tsx
useEffect(() => { if (toSend) void post(toSend); }, [toSend]);
```

按「送出」時設定 `toSend`，effect 負責發請求。按一次，再把面板收合、打開：

```text
寫在 effect：POST 2 次（201、409）
寫在事件處理函式：POST 1 次（201）
```

面板重新出現，effect 又執行，`toSend` 還在，於是再訂一次。這次後端用衝突擋下來，換成「寄通知信」就沒有人擋。

分辨的方法是問**為什麼要執行**。因為使用者按了按鈕，寫在事件處理函式。因為這個元件出現在畫面上，寫在 effect。送出訂單永遠是前者。

### 一串 effect

選了開始時間，要算結束時間，再檢查有沒有超過開放時間，再產生訊息。寫成三個 effect，選 19:30：

```text
一串 effect：19:30–11:00 可以訂 → 19:30–20:30 可以訂 → 19:30–20:30 可以訂 → 19:30–20:30 超過開放時間
渲染時算：19:30–20:30 超過開放時間
```

元件跑了四次。前三次的內容都是錯的，第一次甚至是「19:30 到 11:00，可以訂」。每一步都可能被畫出來，也可能剛好在那一格被按下送出。

v1 還有一個 effect 屬於這一類：`BookingForm` 在 `selection` 改變時，把會議室和時間抄進表單的三個 state。它會讓表單多渲染一次，也讓「誰改了開始時間」有兩個來源。[Ch 21](./21-forms.md) 改寫表單時一起處理。

### 那抓資料呢

v1 的 `useBookings` 在 effect 裡發請求。後端確實是外部系統，寫成 effect 說得通，官方文件也沒有禁止，但列了四個缺點：

1. **伺服器端不執行 effect**。先送出 HTML 的架構（[Ch 31](./31-ssr-hydration-streaming.md)），第一份 HTML 只會有「讀取中」。
2. **容易變成瀑布**。父元件抓完才畫出子元件，子元件才開始抓自己的。
3. **沒有快取也沒有預先載入**。離開再回來，重抓一次。
4. **要自己處理的細節很多**。競態就是其中一個，v1 沒處理，成了 FE-01。

所以現在的建議是交給框架或資料層的函式庫。它們底下可能仍用 effect，但只寫一次、寫對一次。本課先在 [Ch 25](./25-async-race-conditions.md) 把手寫版的競態修好，[Ch 26](./26-server-state-cache.md) 再換成快取。

## 對比與取捨

把 v1 的五個 effect 全部走過一遍：

| 位置 | 外部系統是誰 | 判斷 |
|---|---|---|
| `useVisibleRooms` 篩選 | 沒有 | 刪掉，Ch 16 已完成 |
| `BookingForm` 抄選取 | 沒有 | 不該是 effect，Ch 21 |
| `useLive` 即時連線 | 後端的事件串流 | 該是，缺清理，本章 |
| `useBookings` 抓預約 | 後端 | 可以是，缺取消，Ch 25、26 |
| `BoardContext` 抓會議室 | 後端 | 可以是，只抓一次，Ch 26 一起換 |

五個裡有兩個不該存在，一個寫錯，兩個將來由資料層接手。

要在「事件之後拿到最新的值」，也有幾種選擇：

| 做法 | 重新同步的次數 | 風險 |
|---|---|---|
| 如實列依賴 | 值一變就重做 | 頻繁重連；中間有空窗 |
| 關掉 lint，寫 `[]` | 0 | 過期閉包，往往很久以後才發現 |
| `useEffectEvent` | 只跟真正的依賴 | 用錯地方會藏起該有的重連 |
| 自己用 ref 存最新的函式 | 0 | 19.2 以前的常見做法，更新 ref 的時機容易寫錯 |

## 踩雷集錦

1. **清理時移除不同的函式**：`addEventListener("resize", () => fit())` 配 `removeEventListener("resize", () => fit())`，兩個箭頭函式是不同的物件，等於沒移除。先存成變數，或用 `{ signal }` 一次取消。
2. **`useEffect(async () => …)`**：async 函式回傳 Promise，React 期待的是清理函式。在裡面另外定義 async 函式再呼叫，清理照常回傳。
3. **用 effect 模仿「更新後的回呼」**：想在 `setX` 之後做某件事，就寫一個依賴 `x` 的 effect。下次別的地方也改了 `x`，它也會執行。該做的事寫在事件裡，用區域變數拿新值。
4. **一個 effect 做兩件事**：連線和記錄瀏覽次數放在一起，只要其中一件的依賴變了，另一件就跟著重做。拆成兩個。
5. **把 `ref.current` 放進依賴**：改它不會觸發渲染，React 不會知道它變了，也就不會重新比較依賴。
6. **「只執行一次」的初始化放進 `[]`**：`[]` 的意思是「沒有用到會變的值」，元件重新出現時照樣再執行。整個 app 只該做一次的事，放在 `main.tsx` 的模組層級。

## 進階：再往深一層

### lint 抓到什麼，漏了什麼

`ch17/lint-sample.tsx` 有四個寫錯的 effect，用 `exhaustive-deps` 與 `set-state-in-effect` 兩條規則檢查，再檢查整個 v1：

```bash
node ch17/lint.ts
```

```text
四個寫錯的樣本，抓到 3 個
  lint-sample.tsx:13 exhaustive-deps
  lint-sample.tsx:26 exhaustive-deps
  lint-sample.tsx:5 exhaustive-deps
排程板 v1 的 19 個檔案，抓到 2 個
  BookingForm.tsx:17 set-state-in-effect
  useVisibleRooms.ts:7 set-state-in-effect
```

抓到的三個樣本是：漏寫依賴、依賴每次渲染都新建的物件、把 effect event 放進依賴。v1 抓到的兩個，正好就是上表「不該存在」的那兩個，命中率很高。

漏掉的是第四個樣本：**開了連線卻沒有清理**。`useLive.ts` 一行警告都沒有。工具看得懂依賴寫得對不對，看不懂「這個物件用完要關」。所以 `lint` 全綠時，審查的人仍要親自看每個 effect 有沒有成對。

`exhaustive-deps` 的警告不要關。關掉之後，未來任何人改了 effect 的內容，都不會再有提醒。

### StrictMode 補上這個洞

開發版加上 `<StrictMode>`，元件掛上時會多做一輪「執行、清理、再執行」。打開頁面，什麼都不按，數伺服器上的連線：

```text
v1：連線 2 條
補上清理：連線 1 條
ch17/app：連線 1 條
```

v1 一打開就有兩條。有清理的版本，第一條被關掉了。原本要換六天日期才會停擺的問題，變成第一次載入就能從 Network 面板看到。

官方文件用開關門比喻：門裝好之後，多開關一次，確認鎖是好的。所以看到 effect 執行兩次時，該問的不是「怎麼讓它只跑一次」。正確的問題是：**執行、清理、再執行之後，使用者看到的和只執行一次有沒有不同？** 沒有，就不必管。有，就是清理沒寫好。

用一個 `ref` 記住「已經跑過了」來擋第二次，會連同真正的問題一起蓋住：使用者離開再回來時，那個壞掉的 effect 仍然在。

### 重新同步的粒度

依賴的粗細決定重連的次數。後端如果提供 `/api/events?date=…`，每次只推送一天的變動，那麼 `date` 就變成真正的依賴，換日期**應該**重連。流量變少，換來每次換日期都有一段空窗要補。

這是前後端一起做的決定。前端單方面看到「重連太多次」就改用 `useEffectEvent`，反而會收到錯的那一天。依賴陣列能告訴你的，是目前的介面需要什麼。

## 動手練習

1. **修好計時器**。這個元件要每分鐘更新「現在時間」，並在 `paused` 時停下。它有兩個問題：

   ```tsx
   const [minutes, setMinutes] = useState(845);
   useEffect(() => {
     setInterval(() => { if (!paused) setMinutes(minutes + 1); }, 60_000);
   }, []);
   ```

   <details>
   <summary>參考解答</summary>

   沒有清理；而且 `minutes` 與 `paused` 都是第一次渲染的值，所以加到 846 就不動了，按暫停也沒用。

   ```tsx
   useEffect(() => {
     if (paused) return;
     const id = setInterval(() => setMinutes((m) => m + 1), 60_000);
     return () => clearInterval(id);
   }, [paused]);
   ```

   用函式更新，就不需要讀 `minutes`。`paused` 是真的依賴：暫停時，計時器本來就該停掉。這裡不該用 `useEffectEvent`，那樣計時器會繼續跑，只是每次都不做事。

   再往前想一步：背景分頁的計時器會被瀏覽器放慢，累加會越差越多。要顯示時間，應該每次都讀真的時鐘，計時器只用來提醒「該重讀了」。

   </details>

2. **親眼看到停擺**。執行 `node tools/dev.ts`，打開 Network 面板，連按「後一天」六次以上。最後幾個請求顯示什麼狀態？再打開第二個分頁，會發生什麼事？

   <details>
   <summary>參考解答</summary>

   請求停在等待中（pending），沒有回應，因為還沒有空的連線可以送出去。第二個分頁連首頁都打不開：6 條的上限是整個瀏覽器對同一個網站共用的。

   這也說明為什麼開發時看不出來。開發的人換一兩天日期就重新整理，連線跟著歸零。怡君一整天不重新整理。修這類問題時，測試要模擬使用者的使用方式：長時間、反覆做同一個動作，然後去數資源。

   </details>

3. **該不該是 effect**。逐一判斷，並說明外部系統是誰：(a) 選到預約時，把視窗標題改成會議主旨；(b) 篩選結果是空的時候，自動清掉搜尋字串；(c) 面板打開時，記錄一筆「看過使用率報表」；(d) 按下取消後，顯示「已取消」三秒再消失。

   <details>
   <summary>參考解答</summary>

   - (a) 該。外部系統是瀏覽器的 `document.title`。React 19 也可以直接在元件裡寫 `<title>`，那就連 effect 都不用。
   - (b) 不該。沒有外部系統，這是使用者打字這個事件的後果。而且先問需求：使用者打到一半，字被清掉，是好事嗎？
   - (c) 該。原因是「它出現在畫面上」，外部系統是紀錄服務。開發時包了 StrictMode 會多記一筆，正式版不會。
   - (d) 顯示寫在事件裡；三秒後消失要一個計時器，放在提示元件的 effect 並清理，否則連續取消兩筆時，第一個計時器會提早關掉第二則訊息。

   </details>

## 本章重點整理

- effect 讓外部系統跟上目前的 props 與 state。說不出外部系統是誰，多半不需要它。
- 開始與停止要成對；忘記清理的代價可能是整個畫面停擺，或收到別天的資料。
- 依賴陣列描述程式用了什麼。想改依賴，先改程式。
- 只想在事件發生時讀最新的值，用 `useEffectEvent`；值變了需要重新同步，就老實列進依賴。
- lint 看得懂依賴，看不懂缺少的清理。StrictMode 與「重複操作後數資源」可以補上。

## 自我檢核

- [ ] 能解釋 v1 換到第六天時，為什麼連抓預約的請求都送不出去
- [ ] 看到 `// eslint-disable-next-line react-hooks/exhaustive-deps`，能說出要檢查什麼
- [ ] 能舉出三種不該寫成 effect 的情況與各自的替代寫法
- [ ] 能分辨一個值該列進依賴，還是該放進 `useEffectEvent`
- [ ] 能說明用 ref 擋住 StrictMode 的第二次執行，為什麼是在藏問題

## 延伸閱讀

- **[You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect)** — React 官方文件
  - **讀哪裡**：整頁，當成審查清單用；先讀「Sharing logic between event handlers」與「Chains of computations」
  - **學到什麼**：本章六種情況的完整版，每一種都有改前改後
  - **前提知識**：讀完本章
- **[Lifecycle of Reactive Effects](https://react.dev/learn/lifecycle-of-reactive-effects)** — React 官方文件
  - **讀哪裡**：「Thinking from the Effect's perspective」與「What to do when you don't want to re-synchronize」
  - **學到什麼**：為什麼要從 effect 的角度想，少想元件的掛載與卸載
  - **前提知識**：讀完本章的依賴那一節
- **[Separating Events from Effects](https://react.dev/learn/separating-events-from-effects)** — React 官方文件
  - **讀哪裡**：「Extracting non-reactive logic out of Effects」到「Limitations of Effect Events」
  - **學到什麼**：什麼算「非反應」的邏輯，以及傳參數給 effect event 的理由
  - **前提知識**：看過本章的 `useLive`
- **[A Complete Guide to useEffect](https://overreacted.io/a-complete-guide-to-useeffect/)** — Dan Abramov（2019）
  - **讀哪裡**：「Each Render Has Its Own… Everything」到「Don't Lie to React About Dependencies」
  - **學到什麼**：從閉包一路推導出依賴規則。文章早於 `useEffectEvent`，後半談函式依賴的做法可以和本章對照
  - **前提知識**：[Ch 4](./04-modern-javascript.md) 的閉包

三章下來，排程板少了三個問題。還有一個從 Ch 15 就一直提到、卻沒動手的：打一個字，2880 個格子全部重跑。元件樹、state 的位置、訂閱外部資料，三件事會在下一章合在一起。

→ [Ch 18 — Context 與外部 store：誰該跟著重新渲染](./18-context-external-store.md)
