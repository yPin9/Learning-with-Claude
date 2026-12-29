# Ch 21 — 表單：Actions、驗證與錯誤對應

> **目標**：做出一張送出中不會重送、被拒絕時指得出該改哪一欄、填過的內容不會消失的表單，並能說明受控、非受控與 Actions 各在什麼時候會出事。

> **環境**：`lab/ch21/`、React 與 react-dom 19.3.1（正式版）、Chromium 161。輸出都可以重現。

## 為什麼需要這個？

怡君幫淑芬訂 Seoul 下午四點，按了送出。畫面沒有立刻反應，於是又按一次：

```bash
node tools/repro.ts FE-08
```

```text
FE-08 重現  連按兩下送出，明明訂到卻說失敗
      POST 2 次（201、409），畫面說「E-4090 失敗」
```

第一次送出已經訂到了（201）。第二次撞上第一次剛訂好的那筆（409），於是最後留在畫面上的是失敗。怡君會去訂另一間，結果佔了兩間。

這是 FE-08。它包含兩個錯：重送沒有擋住，以及錯誤只剩一個代碼。[Ch 16](./16-where-state-lives.md) 還找到兩個沒有編號的：訂好之後改選別的時段，畫面仍寫著「訂好了」；選好時段後換一天，會訂到另一天，而表單上從頭到尾沒有寫日期。

表單看起來是前端最普通的一塊，卻同時牽涉瀏覽器的預設行為、React 的 state、網路的不確定，和一個正在等結果的人。這一章把四件事對齊。

## 先建立直覺

想像把申請單交給一個櫃台。

**糟糕的櫃台**：收走單子，過一會兒說「4012，不行」，然後給你一張空白的新單子。你不知道錯在哪，還得全部重寫。你怕沒收到，又交了一張，它就幫你辦了兩次。

**好的櫃台**做四件事：

```
 收件 ─▶ 蓋編號 ─▶ 辦理 ─▶ 成功：唸一次辦了什麼、哪一天
          │                 失敗：原單還你，圈出要改的那一格
          └ 同一張單子再交一次，看編號就知道辦過了，直接給上次的結果
```

收件時就說「收到了，請稍候」，你便不會再交一次。退件時把**原單**還你，而且圈出一格。編號是最後一道保險：就算回條在路上弄丟，你拿同一張單子回來，也不會辦成兩件。

類比失準的地方：櫃台只有一個人在看你的單子。網路上，你無法分辨「櫃台沒收到」和「收到了但回條丟了」，兩者在瀏覽器裡都是同一個錯誤。

## 核心：先看瀏覽器已經會做什麼

不寫任何 JavaScript 的表單：

```html
<form method="post" action="/bookings">
  <label>主旨 <input name="title" required></label>
  <label>開始 <input name="start" type="time" step="1800" required></label>
  <button>送出</button>
</form>
```

它已經會：在輸入框按 Enter 送出；空白的必填欄位擋下來，把焦點移過去並顯示提示；時間欄位給適合裝置的選擇器；用 `name` 把值收集起來送走；點標籤文字等於點欄位。這些都不用寫，前提是用了 `<form>`、`<label>`、`<button>` 與正確的 `type`。

常見的退步是把 `<form>` 換成 `<div>`，送出寫在按鈕的 `onClick`。Enter 失效，`required` 也不再檢查。所以第一條規則：**留著 `<form>`，在它的送出事件上加工**。

### 值住在哪裡：非受控與受控

**非受控**（uncontrolled）：值住在 DOM，React 不管。送出時用 `new FormData(form)` 一次拿走。

**受控**（controlled）：值住在 state，用 `value={title}` 加 `onChange` 餵給輸入框。每打一個字渲染一次。

多數表單用非受控就夠了。需要受控的理由很具體：某一欄變了，別的欄位要跟著變；邊打邊給回饋；或者外面會改表單的內容。排程板的表單三個都有：點格子會帶入時段，改開始時間要連帶移動結束時間。所以它用受控。

## Actions：把「送出中」交給 React

React 19 起，`<form action>` 可以收一個函式：

```tsx
const [message, submit, pending] = useActionState(async (previous, formData) => {
  const res = await post(formData);
  return res.ok ? "訂好了" : "失敗";
}, "");

return <form action={submit}>…</form>;
```

> **語法速讀**：`useActionState` 收一個非同步函式和初始值，給你三樣東西：上次的結果、用來觸發的函式、是否還在進行。前一個結果會當成第一個參數傳進去。

`pending` 從按下那一刻變成 `true`，直到函式結束，不必自己在 `try` 前後各設一次，也不會在丟例外時忘記設回來。按鈕是獨立元件時，可以用 `useFormStatus()` 讀外層 `<form>` 的狀態，不用傳 props；它只讀得到**外面**的表單，寫在畫出 `<form>` 的同一個元件裡永遠是 `false`。

這裡有兩個和直覺不同的行為，都實測給你看。

### 它不會替你擋第二次

```bash
node ch21/twice.ts
```

```text
什麼都不擋，滑鼠：POST 2 次（201、409），畫面說「失敗」，焦點還在按鈕上
什麼都不擋，Enter：POST 2 次（201、409），畫面說「失敗」，焦點還在按鈕上
disabled，滑鼠：POST 1 次（201），畫面說「訂好了」，焦點掉到 <body>
disabled，Enter：POST 1 次（201），畫面說「訂好了」，焦點掉到 <body>
aria-disabled＋擋下送出，滑鼠：POST 1 次（201），畫面說「訂好了」，焦點還在按鈕上
aria-disabled＋擋下送出，Enter：POST 1 次（201），畫面說「訂好了」，焦點還在按鈕上
```

官方文件寫明，`useActionState` 會把多次呼叫**排隊依序執行**。排隊保證順序，不保證只有一次。所以換成 Actions 之後，FE-08 照樣存在，要自己用 `pending` 擋。

擋法也有差別。`disabled={pending}` 最常見，也確實有效，但看最右邊：按鈕一停用，瀏覽器就把焦點拿走，掉回整頁的開頭。用滑鼠的人沒感覺；用鍵盤的人送出之後，下一次按 Tab 會從頁首重新開始。

`aria-disabled` 只宣告「現在不能用」，元素本身照常留在原位，焦點不動。代價是它不會真的擋，要自己在 `onSubmit` 裡擋。排程板用這一種。

### 它會清空你的表單

動作結束後，React 會重設表單。先填好三欄（下拉選 Seoul、文字打「面談」、打勾），送出，再讀畫面：

```bash
node ch21/reset.ts
```

```text
非受控，成功：畫面 請選擇、空白、沒勾
非受控，回傳錯誤：畫面 請選擇、空白、沒勾
非受控，丟出例外：畫面 整個表單不見了
```

第一行合理。第二行是陷阱：後端說「已經有人訂了」，使用者填的東西全沒了。React 對「成功」的定義是**函式沒有丟例外**，回傳一個錯誤訊息，在它看來也是成功。

那就丟例外？第三行：例外會送到最近的錯誤邊界（[Ch 29](./29-error-boundaries.md)），沒有的話整頁消失。可預期的失敗應該用回傳值，這點和[練習 B](./practice-b-typed-api-client.md) 的原則一致。

官方的做法是把送出的 `FormData` 一起回傳，當成下一次的 `defaultValue`：

```text
非受控，錯誤附上原值：畫面 請選擇、面談、有勾
非受控，附上原值，下拉再加 key：畫面 seoul、面談、有勾
```

文字和勾選救回來了，下拉選單沒有。React 只在 `<select>` 第一次出現時套用 `defaultValue`，之後改它沒有作用。第二行替它加上 `key`，值變了就重建一個，才跟得上。

改成受控，值住在 state，總該安全了：

```text
受控，action：畫面 請選擇、面談、沒勾；state seoul、面談、有勾
```

更糟。**畫面顯示「請選擇」，state 裡還是 Seoul**。重設是呼叫瀏覽器原生的 `form.reset()`，下拉與勾選框回到最初的樣子，React 不知道，也就沒有改回來。使用者看到沒選、也沒勾，再按一次送出，送的卻是 Seoul 和有勾。加入重設行為的 [PR](https://github.com/react/react/pull/28804) 寫著它不影響受控欄位，下拉與勾選框實際上會受影響。這是 React 還沒關閉的問題（[issue 30580](https://github.com/react/react/issues/30580)，2026-12-29 查證時仍是開啟，修正的 PR 尚未合併），文字欄位不受影響，所以測試時很容易漏掉。

兩種避法：

```text
受控，action＋擋下 reset：畫面 seoul、面談、有勾；state seoul、面談、有勾
受控，onSubmit＋startTransition：畫面 seoul、面談、有勾；state seoul、面談、有勾
```

第二種是官方文件列出的做法，排程板採用它：

```tsx
function submit(e: FormEvent) {
  e.preventDefault();                                   // 不讓瀏覽器換頁；React 也就不會重設
  if (!pending) startTransition(() => send({ fields, date }));   // useActionState 的觸發函式要在 Transition 裡呼叫
}
```

整理成一句選擇規則：**非受控配 `action`，受控配 `onSubmit`**。

## 錯誤對應：把拒絕翻譯成一個位置和一句話

後端的拒絕長這樣：`{ code: "E-4012", field: "end", rule: "R2" }`。v1 只顯示代碼，把最有用的兩個欄位丟掉了。

翻譯寫成一個純函式 `explain(error, sent)`，回傳「哪一欄」和「說什麼」，放在 `ch21/app/src/errors.ts`。它沒有匯入 React，可以在 Node 裡讓真的後端拒絕 11 次，逐條檢查：

```bash
node ch21/errors.ts
```

```text
沒選會議室｜E-4012 room room｜room｜請選一間會議室。
主旨全是空白｜E-4012 title required｜title｜請寫主旨，別人才知道這個時段在做什麼。
日期壞掉｜E-4012 date format｜整張表單｜系統沒有接受這筆預約，內容都還在。請聯絡行政，並附上代碼 E-4012（date）。
沒填開始｜E-4012 start format｜start｜請選開始時間。
沒填結束｜E-4012 end format｜end｜請選結束時間。
10:00，已經過了｜E-4012 start past｜start｜這個時間已經過了，請選晚一點的時段，或換一天。
16:00 到 15:30｜E-4012 end R2｜end｜結束時間要晚於開始時間。
19:30 到 20:30｜E-4012 start R3｜end｜會議室只開放到 20:00，請提早結束。
五小時｜E-4012 end P1｜end｜一次最長 4 小時，更長的會議請分成兩筆。
和專案週報重疊｜E-4090 — R1｜start｜15:00–16:00 已經有人訂了，請換時段或會議室。
不是 JSON｜E-4000 — —｜整張表單｜系統沒有接受這筆預約，內容都還在。請聯絡行政，並附上代碼 E-4000。
```

（欄位依序是：情況、後端給的代碼與欄位與規則、畫面指向哪一欄、說什麼。）

三個值得停下來看的地方：

**19:30 到 20:30**：後端說錯在 `start`，但開始時間沒有問題，要改的是結束。照抄後端的欄位，使用者會盯著 19:30 想不通。`explain` 多收一個參數 `sent`，就是為了這種判斷。更好的修法是請後端改回報的欄位；在那之前，前端先補上。

**日期壞掉、不是 JSON**：這兩種使用者改不了，是程式的錯。沒有欄位可以指，就說清楚三件事：沒訂成、內容還在、找誰並附上代碼。代碼不是不能出現，它是給支援的人用的，不能當成唯一的說明。

**不認得的規則**：後端明天加一條新規則，前端還沒更新。它會落到最後那句通用的話，不會顯示空白，也不會猜。

文案怎麼寫得讓人改得動，見 [ux_leadership Ch 13](../../product/ux_leadership/13-microcopy.md)；欄位該不該存在、預設值怎麼給，見 [Ch 12](../../product/ux_leadership/12-forms-error-prevention.md)。

### 放到畫面上，三件事缺一不可

```tsx
<input id="end" value={…} aria-invalid aria-describedby="end-error" />
<span id="end-error" className="error">結束時間要晚於開始時間。</span>
```

1. **文字放在欄位旁邊**，用字說明，不靠紅色。
2. **`aria-describedby` 把兩者連起來**。眼睛看得到位置關係，報讀軟體看不到，要靠這個屬性。
3. **焦點移到那一欄**。使用者送出後，視線和焦點還在按鈕上；欄位可能已經捲出畫面。

移動焦點寫在 effect 裡，因為要等錯誤真的出現在 DOM 之後。照 [Ch 17](./17-effects.md) 的問題檢查：外部系統是誰？瀏覽器的焦點。

```tsx
useEffect(() => {
  if (result.is === "failed" && result.problem.field) form.current?.querySelector<HTMLElement>(`#${result.problem.field}`)?.focus();
}, [result]);
```

實際走一遍：

```bash
node ch21/form.ts
```

```text
時段衝突：焦點在 #start，標示有錯，說明「15:00–16:00 已經有人訂了，請換時段或會議室。」；主旨「面談」
改了開始時間：結束變成 20:30，錯誤 0 個
19:30 送出：焦點在 #end，標示有錯，說明「會議室只開放到 20:00，請提早結束。」；主旨「面談」
主旨只有空白：焦點在 #title，標示有錯，說明「請寫主旨，別人才知道這個時段在做什麼。」；主旨「   」
```

第四行說明前後端驗證的關係。主旨欄有 `required`，瀏覽器卻放行了三個空白，因為 `required` 只檢查「不是空字串」。最後擋下來的是後端。

所以分工是：**前端驗證為了快，後端驗證為了對**。前端只放瀏覽器內建、不會和後端打架的檢查（必填、時間格式；半小時一格是板子的格線，後端沒有這條規則）。「最長四小時」這種業務規則不在前端重寫，因為規則改了，兩邊會不同步，使用者就會被一條已經取消的規則擋住。往返一次的代價，多半比維護兩份規則便宜。

## 結果要說得出是哪一份內容

v1 訂好之後改選 17:00，訊息還是「訂好了」。直覺的修法是在每個 `onChange` 裡清掉訊息，然後總有一天漏掉一處。

換個想法：訊息本來就是**針對某一份內容**的。把它們存在一起，顯示時比對一次：

```tsx
type Sent = { fields: Fields; date: string };
type Result = { is: "none" } | { is: "done"; about: Sent; text: string } | { is: "failed"; about: Sent; problem: Problem };

const fresh = result.is !== "none" && result.about.fields === fields && result.about.date === date;
```

`fields` 每次修改都產生新物件（[Ch 4](./04-modern-javascript.md)），所以 `===` 就能回答「內容動過了嗎」。動過，結果就不再顯示。沒有一行程式負責「清除」，也就沒有地方會忘記。

### 日期：把決定寫在畫面上

「選了 12 月 2 日的時段，換到 12 月 3 日才送出」該訂到哪一天？兩種設計都說得通：

| 選取代表 | 換日期之後 | 好處 | 壞處 |
|---|---|---|---|
| 某一天的某一格 | 選取取消 | 不可能訂錯天 | 比較好幾天的同一時段，每天都要重點 |
| 一個時段樣板 | 跟著換到新的一天 | 翻日期找空檔很快 | 沒說清楚就會訂錯天 |

本課選第二種，因為怡君的工作就是替別人找「這週哪天下午四點有空」。選了它，就要補上它的壞處：表單第一行永遠寫著日期，換了日期會說明，訂好的訊息也寫出日期。

```text
12/2 選好時段，換到隔天：「這個時段是在 12月2日週三 選的，現在送出會訂在 12月3日週四。」
送出後：「訂好了：12月3日週四 16:00–17:00，Seoul「面談」」
再選 17:00：「」
```

確認訊息用的是**後端回傳的那筆預約**，不是使用者填的內容。兩者若不同，使用者要看到的是真正存進去的那一份。

這個決定是課程替案例選的，不是唯一答案。換成「第一次使用的訪客自己訂一間」，第一種設計比較安全。

### 選取怎麼進到表單

v1 用 effect 把 `selection` 抄進三個 state。[Ch 17](./17-effects.md) 說它沒有外部系統，不該是 effect。這裡也不能用 `key` 重設整張表單，因為已經打好的主旨要留著。於是用 Ch 16 提過、較少用的那一種，在渲染時比對：

```tsx
if (selection !== picked.selection && !pending) {
  setPicked({ selection, date });
  if (selection) setFields({ ...fields, ...selection, end: plus(selection.start, 60) });
}
```

`!pending` 讓送出中的點選先等一下，結果回來再套用。沒有它，成功後「清空主旨」的那次更新會把剛點的時段一起蓋掉。

## 底層機制：為什麼還需要一把鑰匙

`pending` 擋得住手快，擋不住網路。第一次送出，後端訂好了，回應卻在路上弄丟，瀏覽器只看到連線失敗。使用者合理地再按一次：

```text
v1
  第一次：失敗
  第二次：E-4090 失敗
  後端有 1 筆（回應 201、409）
ch21/app
  第一次：連不上伺服器，不確定有沒有訂到。內容都還在，再按一次送出就好，不會重複訂。
  第二次：訂好了：12月2日週三 16:00–17:00，Seoul「面談」
  後端有 1 筆（回應 201、201）
```

v1 的使用者被**自己的預約**擋住，而且兩次都說失敗。這裡剛好有「時段不能重疊」的規則擋下重複；換成寄信、扣款，就真的做兩次了。

`Idempotency-Key`（冪等鍵）解決這件事。前端替每一次「嘗試」產生一個隨機字串，放在標頭；後端記住「這把鑰匙上次的結果是什麼」，再看到就直接回同一份，不重做。

```tsx
if (attempt.current.body !== body) attempt.current = { body, key: crypto.randomUUID() };
```

難的是決定**什麼時候換新的**。每次按下都換，等於沒有。永遠不換，改了時間再送也會拿到舊結果。這裡的規則是：內容相同就是同一次嘗試，內容一改就換，成功後作廢。它放在 `useRef`，因為畫面不需要顯示它。

```
第一次  鑰匙 K1 ─▶ 後端：沒看過，訂好，記下 K1 → 結果      ✗ 回應弄丟
第二次  鑰匙 K1 ─▶ 後端：看過，直接回上次的結果            ─▶ 訂好了
改 17:00 鑰匙 K2 ─▶ 後端：沒看過，當成新的
```

前端做不到「保證只有一次」。使用者重新整理頁面，鑰匙就沒了。真正的保證在後端：認得鑰匙，或者像 R1 那樣有一條不可能重複的規則。前後端要先講好契約：記多久、同一把鑰匙配不同內容時怎麼辦、失敗的結果要不要記。[Stripe 的文件](https://docs.stripe.com/api/idempotent_requests)是很好的範本，後端怎麼設計見 [system_design](../../systems/system_design/README.md) Ch 18。

所以 FE-08 有三層，各擋不同的事：

| 層 | 擋什麼 | 擋不住什麼 |
|---|---|---|
| `pending` | 等待期間再按一次 | 回應弄丟之後的重送 |
| 冪等鍵 | 同一次嘗試送到好幾次 | 重新整理後重填、兩個分頁各訂一次 |
| 後端規則（R1） | 任何方式造成的重疊 | 沒有這種天然規則的動作，例如寄信 |

## 疊上去，全部重跑

`ch21/app/src/` 有 `BookingForm.tsx`、`errors.ts`、`form.css`。它只用 `useBoard()`，所以疊在 v1 或 Ch 18 的版本上都能用。

```text
FE-08 沒有重現  連按兩下送出，明明訂到卻說失敗
      POST 1 次（201），畫面說「訂好了：12月2日週三 16:00–17:00，Seoul「面談」」
```

`run.sh` 會把 Ch 15 到 21 的五個 overlay 疊在一起，13 條重跑：FE-02、03、04、08、09 不再重現，其餘 8 條和之前相同。衝突時順便呼叫 `reload()`，是因為會撞上別人的預約，代表畫面上的格子已經過期。

## 對比與取捨

| 做法 | 適合 | 代價 |
|---|---|---|
| 純 HTML 表單，伺服器回整頁 | 公開網站、偶爾填一次 | 每次換頁；錯誤時要由伺服器把值填回去 |
| 非受控＋`action` | 欄位彼此獨立，成功後要清空 | 失敗時要把原值傳回來，下拉還要加 `key` |
| 受控＋`onSubmit` | 欄位互相影響、外面會改內容 | 每個按鍵渲染一次；狀態要自己組織 |
| 表單函式庫 | 幾十個欄位、可增減的重複欄位、多步驟 | 多一套概念與相依；錯誤對應仍要自己寫 |

什麼時候該用函式庫（例如 [React Hook Form](https://react-hook-form.com/)，本課沒有裝，未實測）？看有沒有這些需求：動態增減的欄位陣列、離開欄位時才驗證、大表單的渲染效能、哪些欄位改過的追蹤。五個欄位的訂房表單一項都沒有。它們也不會替你解決本章後半的問題：重送、鑰匙、把後端規則翻成人話，仍然是你的工作。

## 踩雷集錦

1. **以為 `useActionState` 會去除重複**：它排隊。沒擋的話每一次都會送。
2. **受控欄位配 `<form action>`**：文字正常，下拉與勾選框會和 state 對不上。測試只測文字欄位就抓不到。
3. **錯誤用 toast 顯示三秒就消失**：使用者正低頭看欄位，抬頭訊息已經沒了。要改什麼的說明，必須留到改好為止。
4. **`await` 之後的 `setState` 沒有包 `startTransition`**：動作結束的結果和你設的 state 會分成兩次出現。官方文件列為目前的限制，要自己再包一次。
5. **把所有例外都說成「連不上伺服器」**：本章的 `catch` 也有這個問題。後端回了 HTML 錯誤頁、解析失敗，也會走到那裡。[Ch 10](./10-runtime-validation.md) 的 `api.ts` 會把它們分開，正式版應該疊上它。
6. **`<button>` 忘了寫 `type`**：在表單裡，預設是 `submit`。「清除」「選日期」這類按鈕要寫 `type="button"`，否則一按就送出。

## 進階：再往深一層

### 送出中要不要鎖住欄位

本章的做法是送出中忽略修改（`if (pending) return`），欄位外觀沒有變。另一種是用 `<fieldset disabled>` 一次停用全部，外觀清楚，但焦點也會掉。還有一種是允許修改，成功後只清空沒改過的欄位，體驗最好，規則也最複雜。等待只有幾百毫秒時差別不大；超過一兩秒，就值得和設計師討論。

### 先顯示結果，再等伺服器

更進一步是按下去立刻在板子上畫出預約，失敗再收回，叫樂觀更新。`useOptimistic` 可以做到，但排程板的衝突率不低，畫出來又收回會讓人困惑。[Ch 26](./26-server-state-cache.md) 會比較兩種做法。

### 沒有 JavaScript 也能送出

`action` 收 Server Function 時，表單在 JavaScript 載入之前就能送出，瀏覽器照原生的方式處理。這需要伺服器端渲染的架構，也帶來新的安全責任：那個函式等於一個公開的 API。見 [Ch 33](./33-server-functions-security.md)。這也是 React 選擇「成功就重設」的原因之一：上面那個 PR 說，這樣和瀏覽器送出後換到新頁面的行為比較接近。

## 動手練習

1. **弄壞它**。把 `BookingForm.tsx` 裡 `submit` 的 `!pending` 判斷拿掉，跑 `node tools/repro.ts FE-08 --overlay ch21/app`。POST 會是幾次？畫面說什麼？先預測。

   <details>
   <summary>參考解答</summary>

   POST 兩次，回應 201、409，畫面**什麼都沒說**，主旨也不見了。

   很多人會猜 201、201，因為內容相同、鑰匙應該也相同。關鍵在排隊：第二次要等第一次結束才開始，而第一次成功時鑰匙已經作廢，第二次拿到的是新鑰匙，於是撞上自己剛訂好的那筆。它的結果描述的是「還有主旨的那份內容」，目前的表單已經清空主旨，對不上，所以不顯示。

   可以改成成功後不作廢嗎？那麼訂好、取消、再訂同一時段時，後端會回上次的結果，說訂好了，其實沒有。所以三層各有用途，`pending` 這一層不能省。

   </details>

2. **加一條規則**。產品決定「主旨最多 30 個字」。前端、後端、`explain` 各要改什麼？使用者貼上 50 個字時，你希望發生什麼事？

   <details>
   <summary>參考解答</summary>

   後端加規則並回 `{ field: "title", rule: "too-long" }`；`explain` 加一個 `case`。前端可以加 `maxLength={30}`，但它會**默默截斷**貼上的文字，使用者不一定發現。比較好的是不截斷，超過時顯示「已經 50 字，最多 30 字」，由使用者決定刪哪裡。

   部署順序也要想：後端先上線而前端沒更新時，會落到通用的那句話，附上代碼，不至於空白。

   </details>

3. **找出三個問題**。

   ```tsx
   <div>
     <input placeholder="主旨" onChange={(e) => setTitle(e.target.value)} />
     <button disabled={saving} onClick={async () => { setSaving(true); await save(); setSaving(false); }}>送出</button>
     {error && <p style={{ color: "red" }}>{error}</p>}
   </div>
   ```

   <details>
   <summary>參考解答</summary>

   - 沒有 `<form>`：按 Enter 不會送出。
   - 沒有 `<label>`，用 `placeholder` 代替：開始打字後就看不到這欄是什麼。
   - `save()` 丟例外時，`setSaving(false)` 不會執行，按鈕永遠停用。

   還可以繼續找：`disabled` 會弄丟焦點；錯誤只有紅色，也沒有連到欄位；`input` 沒有 `value`，成功後想清空也清不掉。

   </details>

## 本章重點整理

- 留著 `<form>`。非受控配 `action`，受控配 `onSubmit` 加 `startTransition`。
- 函式沒有丟例外，React 就當作成功並重設表單，即使你回傳的是錯誤。
- 重送要擋三層：等待中的 `pending`、回應弄丟時的冪等鍵、後端的規則。
- 錯誤對應是「哪一欄、說什麼」；文字、`aria-describedby`、焦點三件都要。
- 結果連同「它在說哪一份內容」一起存，內容改了就自然不再顯示。

## 自我檢核

- [ ] 能說出 `disabled` 與 `aria-disabled` 對鍵盤使用者的差別
- [ ] 能解釋為什麼受控的下拉選單送出後會顯示錯的值
- [ ] 能替一個會扣款的表單，說明前端與後端各要做什麼才不會重複扣
- [ ] 看到一條後端規則，能寫出它對應的欄位與句子，並說出哪些情況不該指向任何欄位
- [ ] 能舉出一條不該在前端重寫的驗證規則，並說明理由

## 延伸閱讀

- **[`<form>`](https://react.dev/reference/react-dom/components/form)** — React 官方文件
  - **讀哪裡**：「Preserving form values after an Action」與其中的「Other ways to control form resets」
  - **學到什麼**：重設行為的正式說明，以及四種控制它的方式
  - **前提知識**：讀完本章
- **[useActionState](https://react.dev/reference/react/useActionState)** — React 官方文件
  - **讀哪裡**：「Caveats」與「How useActionState queuing works」
  - **學到什麼**：為什麼多次呼叫會排隊，以及丟例外時後面的呼叫會怎樣
  - **前提知識**：看過本章的連按實驗
- **[Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)** — MDN
  - **讀哪裡**：「Using built-in form validation」，再看 Constraint Validation API 的表格
  - **學到什麼**：不寫程式就能得到的驗證有哪些，以及怎麼換掉預設的提示文字
  - **前提知識**：基本 HTML
- **[Form notifications](https://www.w3.org/WAI/tutorials/forms/notifications/)** — W3C WAI
  - **讀哪裡**：「Listing errors」與「In-line feedback」
  - **學到什麼**：欄位多的時候怎麼在最上方列出全部錯誤並連過去，本章的表單太短沒有用到
  - **前提知識**：無

表單現在用鍵盤可以完整走完，問題是走不到它前面那一步：選時段。板子上有七十二個格子，按 Tab 一個都停不下來。

→ [Ch 22 — 無障礙實作：鍵盤可用的排程格](./22-accessible-widgets.md)
