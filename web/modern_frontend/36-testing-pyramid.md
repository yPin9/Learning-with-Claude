# Ch 36 — 測試金字塔：單元、元件與整合

> **目標**：面對一個可能出錯的地方，說得出最便宜的哪一層抓得到，並寫出「改壞會紅、重構不會紅」的元件測試。

> **環境**：`lab/ch36/`、Vitest 5.1.2、jsdom 31.3、Testing Library（react 16.3.3、user-event 14.6）、React 19.3.1 開發版、Chromium 161。毫秒每次不同，看量級；紅與綠可以重現。

## 為什麼需要這個？

阿哲請 AI 工具替排程板補測試，半小時得到兩百條，全部是綠的。隔天有兩件事發生：

- 設計師把清單的標籤從 `<span>` 換成 `<strong>`，四十條測試變紅。功能一點都沒壞。
- 怡君回報連按兩下送出會訂到兩筆（FE-08）。兩百條測試，一條都沒有紅。

測試的價值不在數量。一條測試有用，要同時做到兩件事：**東西壞了要紅，東西沒壞要綠**。上面兩件事各違反一條。

後端工程師多半已經有自己的測試習慣，搬到前端會遇到新的問題：畫面算不算實作細節？瀏覽器要不要真的開？後端要用假的嗎？這一章用排程板已知的 13 個問題當考題，逐一問「哪一層最便宜抓得到」，再把答案跑出來。

## 先建立直覺

想像一齣舞台劇從排練到首演：

- **背台詞**（單元測試）：一個人對著鏡子。快，隨時可以做，只驗證這個人記不記得詞。
- **對戲**（元件測試）：兩三個演員在排練室，對手戲是真的，道具用紙箱代替。
- **彩排**（整合測試）：全劇走一遍，仍然在排練室。
- **首演前的技術彩排**（端對端測試）：真的舞台、真的燈光。只有在這裡才會發現布景擋住了出口。

```
          技術彩排   真的瀏覽器      ← 慢，問題出在哪不好找，但什麼都是真的
        彩排         整個 App
      對戲           一個元件＋假後端
    背台詞           一個函式
  劇本校對           型別與 lint     ← 不用演就知道
```

往上走，愈來愈像真的演出，也愈來愈貴。沒有人會為了確認一句台詞把整個劇組叫來；也沒有人只靠背台詞就敢首演。

類比失準的地方：劇組要照順序排練，測試沒有先後，每次存檔都可以全部一起跑。

## 核心實驗：13 個問題，各在哪一層被抓到

`ch36/tests/` 有九條測試，每一條都跑兩次：在 v1 上要紅，在修正版上要綠。只看到紅或只看到綠都不算數。

```bash
node ch36/layers.ts
```

```text
型別：v1 0 個錯（489 ms，兩個版本）
lint：v1 4 個，修正版 0 個（2004 ms）
  Slot.tsx click-events-have-key-events
  Slot.tsx no-static-element-interactions
  BookingForm.tsx set-state-in-effect
  useVisibleRooms.ts set-state-in-effect
通過  lint 在 v1 抓到 FE-02 與 FE-11，修正版沒有
通過  單元  FE-05 開始時間是 null 的預約，不能放進來：v1 紅、修正版 綠，5 ms
通過  單元  FE-12 人在洛杉磯，日期也要是 2 日：v1 紅、修正版 綠，4 ms
通過  元件  FE-01 慢的舊回應不能蓋掉新的：v1 紅、修正版 綠，442 ms
通過  元件  FE-03 取消一筆，備註不能跑到別筆：v1 紅、修正版 綠，332 ms
通過  元件  FE-08 連按兩下送出，只訂一筆，而且說成功：v1 紅、修正版 綠，514 ms
通過  元件  FE-09 換了三天，還是只有一條即時連線：v1 紅、修正版 綠，10 ms
通過  整合  選時段、送出，板子與清單都看得到：v1 綠、修正版 綠，944 ms
通過  整合  FE-06 一筆壞資料，不能賠上整頁：v1 紅、修正版 綠，231 ms
通過  整合  FE-13 換日期的空窗裡，不能掛著前一天的預約：v1 紅、修正版 綠，225 ms
```

**型別抓到零個**。v1 的型別完全正確，13 個問題照樣存在。型別保證的是「前後說法一致」，不保證說法是對的（[Ch 6](./06-structural-typing.md)）。

**lint 免費抓到兩個**。FE-02（算得出來的值存成 state）和 FE-11（可以按的 `<div>`），沒有人寫過一條測試。能交給靜態檢查的，就不要用測試守：它不用準備資料，還會直接指出是哪一行。

**單元測試是毫秒級，元件測試是百毫秒級**，差了大約一百倍。FE-05 和 FE-12 的錯誤完全在一個函式裡，用不著畫面。

**最後一個通過的是正常流程**，在 v1 上也是綠的。這很正常：v1 本來就能訂會議室。只測正常流程的測試套件，會對這 13 個問題全部說「沒問題」。

剩下三條沒有測試守著：

| 問題 | 為什麼不在這裡 | 放在哪一層 |
|---|---|---|
| FE-10 首頁下載用不到的程式 | 要打包之後才看得到 | 大小預算（[Ch 35](./35-code-splitting.md)） |
| FE-07 重新整理回到今天 | 重新整理是瀏覽器的行為 | 端對端（[Ch 37](./37-end-to-end-testing.md)），或本章練習 1 的折衷 |
| FE-04 打一個字重算所有格子 | 畫面正確，只是慢 | 計次測試（練習 2），或效能基準（[Ch 38](./38-performance-profiling.md)） |

### 選層的問法

不要問「這個檔案該寫哪一種測試」。問兩句：

1. **這件事壞掉時，會壞在哪裡？** 壞在一個計算、一段互動、幾個元件的接縫，還是瀏覽器本身？
2. **最低的哪一層，還保留著會壞的那個部分？** 就寫在那裡。

FE-01 是後到的回應蓋掉先到的，會壞的部分是 `useBookings` 和請求的先後，畫面長怎樣無所謂。所以測試直接跑這個 hook，不用整個 App。

## 寫一條元件測試

FE-03 是「取消一筆，備註跑到別筆」。測試照著怡君的操作寫：

```tsx
test("FE-03 取消一筆，備註不能跑到別筆", async () => {
  await backend();
  const { user } = show(<><NextDay /><MyList /></>);
  await user.click(screen.getByRole("button", { name: "到 12/3" }));
  const meeting = (await screen.findByText(/週會/)).closest("li")!; // findByText 找到的一定在 li 裡
  await user.type(within(meeting).getByPlaceholderText("給自己的備註"), "帶投影片");
  await user.click(within(meeting).getByRole("button", { name: "取消" }));
  await waitFor(() => expect(screen.queryByText(/週會/)).toBeNull());
  expect(screen.getByText(/客戶簡報/)).toBeTruthy();
  expect(screen.queryByDisplayValue("帶投影片")).toBeNull();
});
```

> **語法速讀**：`getBy…` 找不到就丟例外；`queryBy…` 找不到回傳 `null`，用來確認「不見了」；`findBy…` 會等，預設最多 1 秒。`/週會/` 是正規表示式，表示包含這兩個字。`within(x)` 把尋找範圍縮到 `x` 裡面。

這段程式沒有提到 `key`、state、`reload`，也沒有任何一個類別名稱。它說的是使用者的話：「取消週會之後，週會不見、客戶簡報還在、備註不能留著」。`MyList` 之後要整個重寫，這條測試一個字都不用改。

### 用什麼找元素

[Testing Library 的文件](https://testing-library.com/docs/queries/about)給了優先順序：

1. `getByRole`：角色加名稱，例如「叫取消的按鈕」。幾乎都該先試它。
2. `getByLabelText`：表單欄位，使用者就是看標籤找的。
3. `getByPlaceholderText`、`getByText`、`getByDisplayValue`。
4. `getByAltText`、`getByTitle`。
5. `getByTestId`：使用者看不到也聽不到，前面都不適用時才用。

順序的理由是「像不像使用者找東西的方式」。附帶的好處是，用角色找不到時，志明的螢幕報讀軟體多半也找不到。上面用 `getByPlaceholderText` 找備註欄，等於測試告訴你：**這個欄位沒有標籤**。補標籤是產品要修的事，不要用 test id 繞過去。

瀏覽器版的同一套觀念（定位器、自動等待）在 [ai_bdd Ch 23](../../ai/ai_bdd/23-frontend-e2e-playwright.md)。

### 後端要怎麼假

`support.tsx` 的做法是開一台真的假後端，只把 `fetch` 的網址補完整：

```ts
vi.stubGlobal("fetch", (path: string, init?: RequestInit) => { sent.push(path); return real(server.url + path, init); });
```

元件、hook、`api.ts` 全部是真的，請求真的走過網路堆疊，後端真的檢查規則。替換的位置選在**自己程式的邊界**，邊界以內一行都不假造。

沒有現成假後端的專案，常用 MSW 做同一件事：在瀏覽器裡用 service worker 攔請求，Node 裡則替換請求相關的類別（本課沒有裝，未實測）。差別在規則要自己再寫一份，會有和真後端漸行漸遠的風險。

`EventSource` 是例外。jsdom 沒有它，所以 `support.tsx` 有一個八行的替身，只記「現在開著幾條」。FE-09 要的就是這個數字。

## 底層機制：元件測試到底執行了什麼

```
測試檔
  │ render()                      真的 React（開發版）
  ▼                                      │ 建立節點
user.click() ──▶ 一連串事件 ──▶ jsdom：用 JavaScript 寫的 DOM
（pointerdown、mousedown、            有：元素、屬性、事件、部分 CSS 層疊
  mouseup、click …）                  沒有：版面、繪製、捲動、換頁
  │
  ▼
元件呼叫 fetch ──▶ 真的 HTTP ──▶ 假後端
```

`user.click()` 不是呼叫 `onClick`。它依序送出一整串事件，途中檢查元素是不是停用、`pointer-events` 是不是 `none`。FE-08 的測試用 `user.dblClick()`，修正版在第一下之後把按鈕停用，第二下就不會觸發。換成直接呼叫兩次處理函式，這個修正根本測不到。

jsdom 是一個在 Node 裡執行的函式庫，不是縮小版的瀏覽器。[它的 README](https://github.com/jsdom/jsdom) 把版面計算和換頁列為不打算做的範圍。後果可以量出來。

### 一行 CSS，jsdom 說沒事

有人想讓板子寬一點，在樣式表加了一行：

```css
#board { position: relative; z-index: 1; margin-right: -300px; }
```

板子向右伸出 300 像素，剛好蓋住右邊的清單。「取消」按鈕還在，只是按不到。同一個操作，兩個環境各跑一次：

```bash
node ch36/css.ts
```

```text
jsdom　　取消一筆預約（樣式表有放進去）：綠
Chromium　原本的樣式：綠（99 ms）
Chromium　改過的樣式：紅，<section id="board">…</section> intercepts pointer events
```

jsdom 真的讀了樣式表，測試裡有一行確認 `z-index` 是 1。但它不計算位置，每個元素的寬高都是 0，沒有「誰蓋住誰」這回事。真的瀏覽器則直接說出是誰擋住了點擊。

這類問題不必勉強在 jsdom 裡測：重疊、溢出、捲動、`position: sticky`、媒體查詢、焦點框看不看得見。[Ch 12](./12-mini-react-elements.md) 的 SVG 也是同一族：HTML 字串一模一樣，圖示就是不顯示。

中間還有一個選項。[Vitest 的 Browser Mode](https://vitest.dev/guide/browser/why) 讓元件測試直接跑在真的瀏覽器裡，2025 年 10 月的 4.0 起不再是實驗功能。它保留「只測一個元件」的範圍，又有真的版面，代價是啟動較慢。要另外裝 `@vitest/browser-playwright` 之類的套件，本課沒有裝，未實測。

## 哪些測試不該紅卻紅了

回到阿哲的第一個麻煩。同一件事「取消一筆預約」，用四種寫法各寫一條：

| 寫法 | 怎麼找 | 檢查什麼 |
|---|---|---|
| 行為 | 角色與名稱 | 那筆預約從畫面消失 |
| 假造模組 | 文字 | `vi.mock` 換掉整個 `api.ts`，檢查 `cancelBooking` 有沒有收到 6 |
| 結構 | `#mine > ul > li > button` | `<li>` 的數量變成 0 |
| 快照 | 不操作 | 整段 HTML 和存起來的一樣 |

然後對程式做兩次重構（行為不變）、三次改壞，看它們各怎麼說：

```bash
node ch36/styles.ts
```

```text
沒有改
  行為 綠　假造模組 綠　結構 綠　快照 綠
重構：換標籤、多包一層
  行為 綠　假造模組 綠　結構 紅（誤報）　快照 紅（誤報）
重構：請求搬到別的模組
  行為 綠　假造模組 紅（誤報）　結構 綠　快照 綠
改壞：取消後沒有重抓
  行為 紅　假造模組 綠（漏掉）　結構 紅　快照 綠（漏掉）
改壞：請求的網址打錯
  行為 紅　假造模組 綠（漏掉）　結構 紅　快照 綠（漏掉）
改壞：按鈕變成 span
  行為 紅　假造模組 綠（漏掉）　結構 紅　快照 紅
答錯次數：行為 0、假造模組 4、結構 1、快照 3
```

沒有改的時候四條都是綠的，光看綠燈分不出好壞。差別要等程式變動才看得到。

**假造模組錯得最多**，五次變動錯四次。它把 `api.ts` 換成假的，於是網址打錯、沒有重抓這兩件事都發生在它看不見的地方。它驗證的是「有呼叫某個函式」，那個函式做了什麼、呼叫之後畫面怎樣，它一概不知。反過來，只是把請求搬到別的檔案，它就紅了，因為它認定的是「從哪個檔案匯入」。

**快照**在「改壞」的前兩項沒反應，因為它只拍了一開始的樣子。加上操作再拍一次會好一些，但重構時照樣會紅。更麻煩的是紅了之後的處理方式：`vitest -u` 一次更新全部，看的人很容易不看內容就更新。快照適合輸出就是產品的東西，例如產生的設定檔；用在元件上，請縮到幾行，讓人真的會讀。用快照固定舊系統現況的做法，見 [agentic_verification Ch 13](../../ai/agentic_verification/13-snapshot-characterization.md)。

**結構**這次只錯一次，運氣不錯。它抓得到改壞，但每次改版面都要跟著改。

Kent C. Dodds 替這兩種錯各取了名字：該綠卻紅叫 false negative，該紅卻綠叫 false positive（[原文](https://kentcdodds.com/blog/testing-implementation-details)）。和醫學檢驗的習慣用法剛好相反，討論時直接說「誤報」和「漏掉」比較不會搞混。兩者有同一個來源：測試綁在**實作細節**上，也就是使用者看不到、也不需要知道的東西。

### 審查測試時問兩句

- 換一種寫法達成同樣的效果，它會紅嗎？會，就是綁到細節了。
- 我把這個功能弄壞，它會紅嗎？**真的去弄壞一次**。沒看過它變紅，就不知道它在測什麼。

第二句可以自動化，叫變異測試，見 [agentic_verification Ch 17](../../ai/agentic_verification/17-mutation-testing.md)。輸入的組合很多時，用 [property-based testing](../../ai/agentic_verification/15-property-based-testing.md) 產生案例。

## 金字塔還是獎盃

**金字塔**出自 Mike Cohn 2009 年的《Succeeding with Agile》：最多的是單元測試，中間是服務層測試，最上面是少量的介面測試。[Cohn 的理由](https://www.mountaingoatsoftware.com/blog/the-forgotten-layer-of-the-test-automation-pyramid)是透過介面測試脆弱、寫起來貴、跑起來久。

**獎盃**是 Kent C. Dodds 提出的形狀：最底下加了一層靜態檢查，最大的一塊是整合測試。[Dodds 的理由](https://kentcdodds.com/blog/the-testing-trophy-and-testing-classifications)是整合測試在「給你多少信心」和「花多少成本」之間最划算。

聽起來互相矛盾，實際上兩邊說的「單元」不是同一個東西。[Martin Fowler 在 2021 年整理過這場爭論](https://martinfowler.com/articles/2021-test-shapes.html)：有人說的單元測試把所有協作對象都換成替身，有人則讓真的協作對象一起跑。後者的「單元測試」，在前者眼中已經是整合測試。定義沒對齊，比例就沒有意義。文中引用的結論是，與其爭比例，不如看測試是不是意圖清楚、邊界明確、跑得快又穩定，而且只在該紅的時候紅。

也要記得時空背景。Cohn 寫書時，介面測試只能開真的瀏覽器，又慢又不穩。今天元件測試幾百毫秒，不開瀏覽器，那一層在當年並不存在。

所以團隊裡有人說「我們要照金字塔，七成單元測試」時，先請對方指一條現有的測試，問它算哪一種。然後把討論換成：上一季的事故，各可以在哪一層被抓到？

## 對比與取捨

| 層 | 本章的一條要多久 | 抓得到 | 抓不到 | 紅了之後 |
|---|---|---|---|---|
| 型別、lint | 不用寫 | 前後不一致、已知的壞寫法 | 說法一致但是錯的 | 直接指出哪一行 |
| 單元 | 約 5 ms | 計算、解析、狀態轉換 | 接起來對不對 | 範圍就是一個函式 |
| 元件＋假後端 | 10–500 ms | 互動、競態、清理、錯誤顯示 | 版面、真的瀏覽器行為 | 範圍是一個元件 |
| 整個 App | 200–900 ms | 元件之間的接縫 | 同上 | 要找一下是誰 |
| 真的瀏覽器 | 本章單一操作約 0.1 秒，另加啟動 | 幾乎全部 | 真的使用者與裝置 | 要看錄影與紀錄 |

分配的原則是把每個問題推到**還抓得到的最低一層**，上面那層只留「下面證明不了」的部分。邏輯很重的元件，把規則抽成純函式，例如 [Ch 16](./16-where-state-lives.md) 的 `reduce(form, action)`，就能從元件層降到單元層。

## 踩雷集錦

1. **用 `getBy…` 確認東西不見了**：`expect(screen.getByText("週會")).toBeNull()` 永遠不會通過，找不到時 `getBy` 直接丟例外。要用 `queryBy…`。而且「不見了」要配一個前提：先確認它曾經出現過，否則打錯字的測試也會是綠的。
2. **測試之間共用的東西沒有清乾淨**：同一個檔案的測試共用一份 jsdom。我寫這一章時，FE-13 單獨跑會過，接在 FE-06 後面就失敗。原因是修正版把日期寫進網址，前一條測試按了「後一天」，網址留給了下一條。清單包括網址、`localStorage`、計時器、替換過的全域變數。
3. **假的計時器卡住等待**：`vi.useFakeTimers()` 之後呼叫 `findBy…` 或 `user.click()`，會一路等到逾時，因為它們內部也在等計時器（實測）。改成 `vi.useFakeTimers({ shouldAdvanceTime: true })`，或只在需要的那幾行用 `act(() => vi.advanceTimersByTime(100))`。
4. **忘記 `await`**：`user.click()` 和 `findBy…` 都回傳 Promise。漏掉 `await`，斷言會在操作之前執行，或測試結束後才失敗。Vitest 5 會讓沒有 `await` 的 `expect(…).resolves` 直接失敗，其他情況要靠型別感知的 lint 規則。
5. **拿涵蓋率當目標**：涵蓋率說的是「哪些行執行過」，沒有說「錯了會不會被發現」。快照那條測試執行了 `MyList` 的每一行渲染，三次改壞漏掉兩次。涵蓋率適合用來找完全沒碰到的地方，不適合拿來驗收。

## 進階：再往深一層

### 先證明測試真的碰到了那個情況

這一章有三條測試，在斷言之前先檢查前提：

```ts
expect(new Date("2026-12-02").getDate()).toBe(1); // 先確認時區真的換了，否則下一行是白測
expect(sent).toContain("/api/bookings?date=2026-12-03"); // 前提：12/3 真的問過
expect(getComputedStyle(document.querySelector("#board")!).zIndex).toBe("1"); // 樣式真的有套用
```

第三條救了我一次。Vitest 預設不處理 CSS，匯入的樣式表是空字串。沒有這一行的話，「jsdom 說沒事」會是綠的，但理由完全錯：它根本沒有讀到那行樣式。

原則是：**測試要在前提不成立時失敗，不能安靜地通過**。凡是斷言「沒有發生某件事」，都要問一次「它有機會發生嗎？」。

### 標準答案從哪裡來

測試把結果和「標準答案」比。答案如果來自受測的程式自己，兩邊會一起錯。這門課碰過三次：

- [Ch 13](./13-mini-react-reconciliation.md) 用迷你版自己從頭畫一次當答案，結果順序反了也通過，因為兩邊反得一模一樣。
- [練習 B](./practice-b-typed-api-client.md) 拿掉回應檢查之後，23 項仍有 22 項是綠的，因為只有一項餵了壞資料。
- [練習 C](./practice-c-extend-mini-react.md) 把同一份測試拿去跑真的 React，抓到兩條寫歪的預期。

請 AI 工具「替這段程式寫測試」時特別容易發生。它讀了實作，把現在的行為抄成預期結果，於是 bug 也被寫進測試裡保護起來。給它規格或使用者的描述，不要只給程式碼，並且要求它示範每一條測試會因為什麼改動而變紅。

### 元件測試裡的 `act`

React 的開發版有時會警告「not wrapped in act(…)」。意思是：有一次 state 更新發生在測試沒有等待的時候，斷言看到的可能是更新前的畫面。Testing Library 的 `render`、`user`、`findBy`、`waitFor` 都已經處理好。看到這個警告，多半代表測試結束時還有請求在路上，正確的做法是等到那件事的結果出現，不是把 `act` 到處包。

## 動手練習

1. **替 FE-07 找一個便宜的測法**。「重新整理」要真的瀏覽器，但有沒有辦法在 jsdom 裡測到大部分？限制是什麼？

   <details>
   <summary>參考解答</summary>

   ```tsx
   render(<App />);
   await user.click(await screen.findByRole("button", { name: "後一天" }));
   expect(screen.getByText(/12月3日/)).toBeTruthy();
   cleanup();          // 元件全部消失，只剩網址
   render(<App />);
   expect(screen.getByText(/12月3日/)).toBeTruthy();
   ```

   v1 會紅、修正版會綠。它模擬的是「元件全部重建，只有網址留著」。測不到的部分：存在模組變數裡的日期也會活過 `cleanup()`，卻活不過真的重新整理，這種錯誤寫法會被誤判成正確。端對端測試裡留一條真的 `page.reload()` 就能補上。

   </details>

2. **替 FE-04 寫一條計次測試**。用 `app/src/probe.ts` 的 `__probe`。打一個 `r`，60 間會議室全部符合，畫面不會變，`Slot` 應該執行幾次？記得檢查前提。

   <details>
   <summary>參考解答</summary>

   ```tsx
   await backend({ seed: "large" });
   render(<App />);
   await waitFor(() => expect(document.querySelectorAll(".row")).toHaveLength(61)); // 60 間加上時間刻度
   vi.stubGlobal("__probe", {});
   await user.type(screen.getByLabelText("找會議室"), "r");
   expect(globalThis.__probe!.Board).toBeGreaterThan(0); // 前提：真的有重新渲染，而且計數有作用
   expect(globalThis.__probe!.Slot ?? 0).toBe(0);
   ```

   v1 得到 2880，修正版 0。這條測試刻意綁在實作細節上（執行次數），所以要少用：只守住量過、確定會影響使用者的地方，並在旁邊寫下原因。沒有前提那一行，`probe` 改名之後它會永遠是綠的。

   </details>

3. **審查這條測試**。它保護了什麼？你會怎麼改？

   ```tsx
   vi.mock("./useBookings.ts", () => ({ useBookings: () => ({ bookings: [], reload: vi.fn() }) }));
   test("renders board", () => {
     const { container } = render(<App />);
     expect(container.querySelector("#board")).not.toBeNull();
   });
   ```

   <details>
   <summary>參考解答</summary>

   它保護的是「App 在沒有資料時不會丟例外，而且有一個 id 叫 `board` 的元素」。名字說的是「畫出板子」，實際上格子、預約、日期全部沒檢查。資料那一層被整個換掉，接錯也不會知道。

   改法：用假後端取代 `vi.mock`；等到「專案週報」出現，再確認它在 Tokyo 那一列。名字改成說得出行為的一句話，例如「打開時看得到今天的預約」。改完把 `Row` 裡的篩選條件弄壞一次，確認它會紅。

   </details>

## 本章重點整理

- 好的測試要同時做到兩件事：壞了會紅，沒壞會綠。沒看過它變紅，就還沒驗證過它。
- 把每個問題推到還抓得到的最低一層。能交給型別與 lint 的，不要用測試守。
- 替身放在自己程式的邊界（網路），邊界以內跑真的。假造自己的模組，五次變動錯了四次。
- jsdom 沒有版面。重疊、捲動、媒體查詢要到真的瀏覽器才測得到。
- 斷言「沒有發生」之前，先證明它有機會發生。

## 自我檢核

- [ ] 給你一個 bug，能說出最低哪一層抓得到，以及那一層保留了什麼
- [ ] 能解釋 `getByRole` 找不到元素時，為什麼可能是產品的問題
- [ ] 能指出一條測試是「誤報」還是「漏掉」，並說出它綁到了什麼
- [ ] 能說出三種 jsdom 抓不到的問題
- [ ] 有人主張「單元測試要佔七成」時，能先問對方單元怎麼定義

## 延伸閱讀

- **[On the Diverse And Fantastical Shapes of Testing](https://martinfowler.com/articles/2021-test-shapes.html)** — Martin Fowler（2021）
  - **讀哪裡**：整篇，約十分鐘
  - **學到什麼**：金字塔與獎盃之爭為什麼多半是定義不同，以及該把力氣放在哪裡
  - **前提知識**：讀完本章
- **[Testing Implementation Details](https://kentcdodds.com/blog/testing-implementation-details)** — Kent C. Dodds
  - **讀哪裡**：誤報與漏掉兩段；範例用的是舊的 class 元件與 Enzyme，看觀念就好
  - **學到什麼**：為什麼說元件有兩種使用者，以及怎麼判斷一件事算不算細節
  - **前提知識**：看過本章的對照表
- **[About Queries](https://testing-library.com/docs/queries/about)** — Testing Library 官方文件
  - **讀哪裡**：「Types of Queries」的表格與「Priority」
  - **學到什麼**：每一種查詢在找到零個、一個、多個時各怎麼反應
  - **前提知識**：寫過一條元件測試
- **[Why Browser Mode](https://vitest.dev/guide/browser/why)** — Vitest 官方文件
  - **讀哪裡**：「Motivation」與「Drawbacks」
  - **學到什麼**：官方自己怎麼看模擬環境的限制，以及 Browser Mode 不能取代什麼
  - **前提知識**：讀完本章的 CSS 實驗

最低的幾層都守住了，還有一些事只有真的瀏覽器說得準：重新整理、版面、整條旅程。貴的那一層該放哪幾條、怎麼讓它不要時好時壞，是下一章的事。

→ [Ch 37 — 端對端測試](./37-end-to-end-testing.md)
