# 練習 D — 可搜尋的會議室選單元件

> **目標**：把 Ch 19–24 學到的東西拼起來，寫一個能打字搜尋的選單，讓只用鍵盤的人、用注音的人、用報讀軟體的人都能選到會議室。完成後，你說得出哪些行為有規範可循、哪些是自己的決定，也知道哪些事測試沒有回答。

> **環境**：`lab/practice-d/`、React 19.3.1（檢查用開發版加 `StrictMode`）、TypeScript 7.1.2、Chromium 161、axe-core 4.14.1。**組字是用瀏覽器的除錯介面模擬的，不是真的輸入法；也沒有用真的報讀軟體測過。** 規範的查證日期是 2026-12-29。

## 背景與動機

北辰設計只有三間會議室時，表單上的 `<select>` 夠用。後來集團把另一棟樓也接進來，變成 60 間。怡君的問題變成：「有視訊設備、坐得下八個人的是哪幾間？」`<select>` 只能從頭捲到尾。

阿哲花一個下午做了可以打字的選單，展示時很順。上線之後收到三則回報：

- 怡君用注音打「視訊」，候選字還沒選完，選單就替自己選了 Taipei。
- 志明按了方向鍵，報讀軟體一聲不響，只好放棄。
- Kevin 在對話框裡按 Esc 想收起清單，整個對話框連同填好的內容一起不見。

三個問題的程式碼都沒有例外，axe 也沒有意見。這個練習要你把它做對。

### 先問有沒有原生元素

[Ch 22](./22-accessible-widgets.md) 的第一題要先回答。這裡有兩個候選：

- **`<select>`**：選項少、看名稱就認得，就用它。鍵盤、手機、報讀軟體都處理好了。三間會議室不值得換掉它。
- **`<input list>` 加 `<datalist>`**：可以打字，但什麼字都能送出去，本來就不限制在選項之內。[MDN](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/datalist) 另外列了三個無障礙的顧慮：選項的字不會跟著頁面放大、高對比模式下沒辦法調整樣式、有些報讀軟體與瀏覽器的組合不會唸出建議內容。

60 間、要用設備找、只能選清單上有的，兩個都不合用，才輪到自己做。真的上線前還有第三個選項：用經過多種報讀軟體測試的函式庫。這裡自己寫一次，是為了之後看得懂它們在處理什麼，也有能力驗收。

## 先建立直覺

想像一位講者，一手拿麥克風，一手拿雷射筆。

```
  麥克風（真正的焦點）             雷射筆（目前停在哪一項）
  ┌──────────────────┐             ┌──────────────────┐
  │ 會議室 [視訊|   ] │             │  Room 03         │
  └──────────────────┘             │● Room 06  ◀── ↓  │
   打的字一直進到這裡               │  Room 07         │
                                   └──────────────────┘
        aria-activedescendant = "Room 06 那一項的 id"
```

麥克風始終在手上，所以隨時可以繼續講（打字）。紅點在投影片上移動，不影響誰在說話。Ch 22 的排程格是把麥克風遞給每一格（roving tabindex），選單不能這樣做，遞出去就不能打字了。

類比失準的地方：現場的人看得到紅點，報讀軟體看不到。`aria-activedescendant` 就是講者開口說「我現在指的是第二列」。阿哲只畫了紅點，沒有開口，志明才會什麼都沒聽到。

## 任務規格

### 開始

```bash
cd web/modern_frontend/lab
cp -R practice-d/starter practice-d/my-picker
node practice-d/play.ts practice-d/my-picker      # 打開它印的網址，頁面下方可以切換八種情境
node practice-d/check.ts practice-d/my-picker     # 另一個終端機
```

你寫的是 `my-picker/Picker.tsx`，匯出 `Picker` 與 `Texts`。可以加別的檔案。使用它的頁面在 `practice-d/src/`，不用改。樣式已經給好，靠角色與狀態選取，屬性寫對了才會好看。

### 介面

| prop | 型別 | 說明 |
|---|---|---|
| `label` | `string` | 看得見的標籤，也是輸入框與清單的名稱 |
| `items` | `readonly T[]` | 選項。`T` 可以是會議室，也可以是數字 |
| `keyOf`、`labelOf` | `(item: T) => string` | 唯一的代號；選了之後寫進輸入框的字 |
| `detailOf`、`searchOf` | 同上，選填 | 清單裡的補充說明；拿來比對的字，沒給就用 `labelOf` |
| `value`＋`onChange` | `T \| null` | 受控。兩個一定要一起給 |
| `defaultValue` | `T \| null` | 不受控，`onChange` 可有可無。不能和 `value` 一起給 |
| `texts` | `{ toggle: string; count: (n: number) => string }` | 元件要說的每一句話 |

用錯的寫法要**編不過**。最外層用 `className="picker"`，展開按鈕用 `className="toggle"`，結果數用 `className="count"`，給好的樣式才套得上。

### 鍵盤

中間一欄是 W3C 的 [APG combobox 樣式](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)怎麼說（2026-12-29 讀）。它是指引，留了不少選項；右欄是這個練習的決定。

| 按鍵 | APG | 本題規格 |
|---|---|---|
| ↓ | 移到清單第一項；已在清單裡就往下 | 照做，清單收著就先打開 |
| ↑ | 選用：移到最後一項 | 要做 |
| 到底再按 ↓ | 停住或回到輸入框；官方範例是繞回第一項 | 三種都可以 |
| Alt＋↓、Alt＋↑ | 選用：只打開、收起 | 要做 |
| Enter | 接受停著的那一項，游標放到字尾 | 照做，而且**不能順便送出表單** |
| Esc | 收起清單；選用：清單收著時清空輸入框 | 只收清單。清單收著時不要攔 |
| ←、→ | 回到輸入框並移動游標 | 照做 |
| Home、End | 選用，兩種做法 | 移動文字的游標 |
| 打字 | 回到輸入框，繼續打 | 照做 |
| Tab | 這種可輸入的樣式沒有寫 | 選取停著的那一項，焦點照常往下走 |

還有四個情況 APG 沒有規定，這裡寫清楚：

- **沒有停在任何一項時按 Enter**：清單開著就收起來，不替人選。清單收著、字還沒定案（例如打了 `tok`），先把字定案，這一下不送出。字已經定案才讓表單送出。
- **離開輸入框時，字怎麼定案**：清空就是不選（`null`）；剛好是某一項的完整名稱就選它；其他的還原成原本的值。
- **打字途中不呼叫 `onChange`**，也不自動停在第一項。
- **得到焦點不會自己打開**。

### 其他行為

1. **組字中**：不篩選、不更新結果數，按鍵一律不處理。定字之後才篩選。
2. **搜尋**：不分大小寫，全形與半形視為相同，比對 `searchOf` 的任何一段。
3. **朗讀區域**：用 `<output>` 或 `role="status"`，頁面一開始就要存在。內容是 `texts.count(n)`，所有人都看得到。按方向鍵時不能變。
4. **沒有結果**：不留空的清單，`aria-expanded` 是 `false`，由朗讀區域說明。
5. **資料會自己變**：清單開著時，會議室可能增加或移除。停著的那一間要跟著走；不見了就不停在任何一項。
6. **60 間不卡**：按一次方向鍵，只動到幾個屬性，不能重建清單。
7. **元件裡沒有寫死的句子**，同一頁可以放兩個。
8. 重新打開已經選好的選單，要看得到全部選項。

### 不可以

加裝套件；用 `any` 或 `@ts-ignore` 讓型別閉嘴。可以匯入 `ch20/src/useControllable.ts`。

## 期望輸出範例

起點只有標籤與輸入框，大部分項目會說同一句話（節錄）：

```text
失敗  用錯的六種寫法都編不過：給了 value 卻沒有 onChange，畫面永遠不會變；value 和 defaultValue 只能給一個
失敗  ↓ 打開並停在第一項、↑ 停在最後一項，焦點不離開輸入框：找不到名稱是「會議室」的 combobox
3/28 通過
```

全部完成時最後一行是 `28/28 通過`。做到一半會看到這種訊息：

```text
  組字中｜組字中按 ↓ 再按 Enter：輸入框要 "ㄕˋ"，得到 "Taipei"；onChange 收到要 []，得到 ["taipei"]；清單開著要 true，得到 false
```

這就是怡君遇到的事：按 ↓ 是要翻候選字，按 Enter 是要確認候選字，選單卻把兩下都當成給自己的。

## 如果你卡住了

1. **不知道要幾個 state**：先問哪些算得出來。篩選後的清單、清單是否真的展開、輸入框要顯示什麼，都可以從別的值算。我的版本有四個：打到一半的字、已經確定的搜尋字、開著沒有、停在哪一項。
2. **受控時外面不收，畫面卻改了**：你把選到的名稱存進輸入框的 state 了。試試讓「打到一半的字」可以是 `null`，代表「沒有在編輯，請顯示目前的值」。
3. **點選項沒有反應**：按下滑鼠的瞬間，輸入框就失去焦點，`onBlur` 收起清單，等到 `click` 要發生時，那個選項已經不在了。能不能讓焦點不要離開？
4. **注音打完，清單沒有變**：印出 `compositionend` 和最後一次 `input` 的先後。最後一次 `input` 的 `isComposing` 是什麼？
5. **`isComposing` 找不到**：React 的鍵盤事件沒有這個欄位，要從 `e.nativeEvent` 拿。
6. **停在選項上，報讀軟體怎麼知道**：輸入框的 `aria-activedescendant` 要等於那個選項的 `id`，而且那個選項當下要真的在頁面上。

## 實作步驟建議

### Step 1：介面與型別

先讓型別的四項通過。受控與不受控用可辨識聯集分開（[Ch 7](./07-narrowing.md)），不能出現的欄位寫成 `?: never`（[Ch 20](./20-component-design.md)）。

型別參數靠推論。`calls.tsx` 用 `[30, 60, 90]` 當選項時，`onChange` 收到的必須是 `number | null`，使用的人不用寫任何型別。

### Step 2：看得到、打得開

輸入框用 `<input role="combobox">`，清單是 `role="listbox"` 裡面放 `role="option"`。`aria-expanded` 要和畫面一致，`aria-controls` 指到清單。

每個 `id` 從 `useId()` 開始組。先做展開按鈕與滑鼠點選，它們最容易看出對錯。按鈕設 `tabIndex={-1}`：鍵盤已經有 ↓ 可以用，不必多停一站；手機上的使用者則靠它打開整份清單。

### Step 3：鍵盤

所有按鍵都在輸入框的 `onKeyDown` 處理，因為焦點沒有離開過。兩個原則：

- **處理了才 `preventDefault()`**。Esc 收起清單時要攔，否則外面的 `<dialog>` 也會收到；清單本來就收著時不攔，否則對話框關不掉。
- **不認得的組合鍵不要碰**。Shift＋End 是選取文字。APG 特別寫了一段重要提醒：不要攔截瀏覽器原本的文字編輯按鍵。

焦點沒有移動，瀏覽器就不會幫你把選項捲進可見範圍。這是和 roving tabindex 最容易忽略的差別，要自己呼叫 `scrollIntoView({ block: "nearest" })`。

### Step 4：受控與定案

寫 `settle()`，在 `onBlur` 時處理沒打完的字。寫完之後做一個測試：外面規定不能選 Tokyo，你選了 Tokyo，輸入框應該顯示什麼？

### Step 5：組字

規格是輸入法工作時完全不插手。難處在於「正在工作」有兩種樣子：

```
UI Events 規格的順序   keydown(Enter, 組字中) ─▶ compositionend
                          isComposing = true

macOS 版 Safari 的順序  compositionend ─▶ keydown(Enter)
                                           isComposing = false，keyCode = 229
```

第二種順序下，確認候選字的那一下 Enter 看起來像一般的 Enter。[WebKit 的錯誤單](https://bugs.webkit.org/show_bug.cgi?id=165004)從 2016 年就開著。2026 年 4 月修好並標成已解決，[6 月又因為太多退化回報而關掉](https://bugs.webkit.org/show_bug.cgi?id=317127)，錯誤單的狀態卻仍寫著已修正（2026-12-29 查）。只看錯誤單標題的人，會以為可以把這段處理刪掉了。

所以兩個都要看：`isComposing`，或 `keyCode === 229`。`keyCode` 已經標成不建議使用，但 [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event) 仍建議在這個情況下檢查它。我沒有在 Safari 上實測，檢查器是照上圖的順序模擬。

### Step 6：朗讀、語言、整合

`<output>` 從一開始就放在頁面上，內容可以是空的。MDN 對[朗讀區域](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions)的說明是先有區域、之後才改內容，連同內容一起插進來的，不一定會唸。

單數複數由外面決定，元件只交出數字。中文沒有差別，英文有 `1 room` 與 `2 rooms`，有些語言更多（[Ch 24](./24-internationalization.md)）。元件自己拼 `n + " 間"`，就等於替所有語言做了決定。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作（示範，不是唯一的寫法）</summary>

完整檔案在 `lab/practice-d/solution/Picker.tsx`。旁邊的 `alt/` 是另一種寫法，結構差很多，也全部通過。

**型別**：

```tsx
export type Texts = { toggle: string; count: (n: number) => string };

type Control<T> =
  | { value: T | null; onChange: (item: T | null) => void; defaultValue?: never }
  | { value?: never; onChange?: (item: T | null) => void; defaultValue?: T | null };

export type PickerProps<T> = Control<T> & {
  label: string;
  items: readonly T[];
  keyOf: (item: T) => string;
  labelOf: (item: T) => string;
  detailOf?: (item: T) => string;
  searchOf?: (item: T) => string;
  texts: Texts;
};
```

**狀態，與從狀態算出來的東西**：

```tsx
const fold = (s: string): string => s.normalize("NFKC").trim().toLowerCase(); // NFKC 會把全形英數轉成半形

const [value, setValue] = useControllable<T | null>({ value: given, defaultValue, onChange });
const [typed, setTyped] = useState<string | null>(null); // null＝沒有在編輯，輸入框顯示目前的值
const [query, setQuery] = useState(""); // 已經確定的字；組字到一半的不算
const [open, setOpen] = useState(false);
const [at, setAt] = useState<string | null>(null); // 停在哪一項。存 key，清單變了也不會指錯

const idOf = (item: T): string => `${id}-${encodeURIComponent(keyOf(item))}`;
const text = typed ?? (value === null ? "" : labelOf(value));
const shown = query === "" ? items : items.filter((x) => fold(searchOf(x)).includes(query));
const expanded = open && shown.length > 0;
const active = expanded ? shown.find((x) => keyOf(x) === at) : undefined;
const activeId = active === undefined ? undefined : idOf(active);

useLayoutEffect(() => {
  if (activeId) list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
}, [activeId]);
```

**選取與定案**：

```tsx
function search(raw: string) { setQuery(fold(raw)); setOpen(true); setAt(null); }
function close() { setOpen(false); setAt(null); }

function choose(item: T) {
  flushSync(() => { close(); setTyped(null); setQuery(""); setValue(item); }); // 先讓新的字進到 DOM，才能放游標
  const el = input.current;
  el?.setSelectionRange(el.value.length, el.value.length);
}

function settle() {
  close(); setQuery(""); setTyped(null);
  if (typed === null) return;
  const want = fold(typed), same = items.filter((x) => fold(labelOf(x)) === want), only = same[0];
  if (want === "") { if (value !== null) setValue(null); }
  else if (same.length === 1 && only !== undefined && (value === null || keyOf(only) !== keyOf(value))) setValue(only);
}
```

**按鍵**：

```tsx
function move(step: 1 | -1) {
  setOpen(true);
  const from = active === undefined ? -1 : shown.indexOf(active);
  const to = from < 0 ? (step === 1 ? 0 : shown.length - 1) : (from + step + shown.length) % shown.length;
  const next = shown[to];
  setAt(next === undefined ? null : keyOf(next));
}

function pressed(e: KeyboardEvent<HTMLInputElement>) {
  if (e.nativeEvent.isComposing || e.keyCode === 229) return; // 輸入法正在用這個鍵；229 是給 Safari 的
  if (e.key === "Tab") { if (active !== undefined) choose(active); return; } // 不攔，焦點照常往下走
  if (e.altKey && e.key === "ArrowDown") { e.preventDefault(); setOpen(true); return; }
  if (e.altKey && e.key === "ArrowUp") { e.preventDefault(); close(); return; }
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
  switch (e.key) {
    case "ArrowDown": e.preventDefault(); move(1); break;
    case "ArrowUp": e.preventDefault(); move(-1); break;
    case "Enter":
      if (active !== undefined) { e.preventDefault(); choose(active); }
      else if (expanded) { e.preventDefault(); close(); }
      else if (typed !== null) { e.preventDefault(); settle(); } // 字還沒定案，不能讓表單拿舊的值送出去
      break;
    case "Escape":
      if (expanded) { e.preventDefault(); close(); } // 只收清單，不要連外面的對話框一起關
      break;
    case "ArrowLeft": case "ArrowRight": case "Home": case "End":
      setAt(null); // 這些鍵屬於文字，游標由瀏覽器移動
      break;
  }
}
```

**畫面**（省略按鈕與 `className`）：

```tsx
<label id={`${id}-label`} htmlFor={id}>{label}</label>
<input
  ref={input} id={id} type="text" role="combobox" autoComplete="off" spellCheck={false}
  aria-autocomplete="list" aria-expanded={expanded} aria-controls={expanded ? `${id}-list` : undefined} aria-activedescendant={activeId}
  value={text}
  onChange={(e) => {
    setTyped(e.target.value); // 組字中也要跟著更新，否則 React 會把字改回去
    if (!(e.nativeEvent as InputEvent).isComposing) search(e.target.value); // 文字框的 change 來自 input 事件
  }}
  onCompositionEnd={(e) => search(e.currentTarget.value)} // 組完之後不會再有 input 事件，要自己補一次
  onKeyDown={pressed} onClick={() => setOpen(true)} onBlur={settle}
/>
<output>{open ? texts.count(shown.length) : ""}</output>
{expanded && (
  <ul ref={list} id={`${id}-list`} role="listbox" aria-labelledby={`${id}-label`} onMouseDown={(e) => e.preventDefault()}>
    {shown.map((x) => (
      <li key={keyOf(x)} id={idOf(x)} role="option" aria-selected={x === active} onClick={() => choose(x)}>
        {labelOf(x)}{detailOf && <> <small>{detailOf(x)}</small></>}
      </li>
    ))}
  </ul>
)}
```

**解答說明**

**`typed` 可以是 `null`，省掉一整類錯誤。** 沒有在編輯時，輸入框的字永遠從 `value` 算出來。外面拒絕、外面改值、清掉，都不用另外同步，也不需要 effect（[Ch 16](./16-where-state-lives.md)）。

**`typed` 和 `query` 分成兩個。** 組字中，輸入框的字一直變，搜尋條件不能變。合成一個就得再加一個「組字中」的旗標去擋。

**`onMouseDown` 擋掉預設行為，焦點就不會離開輸入框。** 另一種常見解法是在 `onBlur` 裡延遲 200 毫秒再收清單，它把順序問題換成時間問題：按住滑鼠久一點就失效。

**`onCompositionEnd` 那一行依賴事件順序。** 規格裡組字的最後一次 `input` 發生在 `compositionend` 之前。Safari 的順序若相反，會多搜尋一次同樣的字，結果不變。

**`aria-selected` 標的是停著的那一項**，不是已經選好的值。APG 的說法是選取跟著焦點走。想標出目前的值，可以加一個勾，並替它準備文字。

**沒有 `memo`。** 理由在後面的數字裡。

</details>

## 規格裡兩個值得爭論的決定

### Tab 要不要選取

「按 ↓ 停在 Tokyo，然後直接 Tab 離開」，算選了嗎？APG 給可輸入的樣式沒有寫；只能選、不能打字的那個範例則寫 Tab 會選取。

[Sarah Higley 的可用性研究](https://www.24a11y.com/2019/select-your-poison-part-2/)提供了線索：參與者都使用某種輔助科技，不管有沒有開報讀軟體，靠鍵盤操作的人常常沒按 Enter 就 Tab 走掉。作者也提醒，12 個人的研究只能指出方向，不能當成定論。

這裡選「算」。停在某一項是使用者按方向鍵的結果，丟掉它，對方會以為選好了。反過來，如果元件會**自動**停在第一項，Tab 就選取便很危險：打錯字離開，會選到一間從沒看過的會議室。這兩個決定要一起做。

同一份研究也說，篩選本身讓一些人困惑，特別是選好之後清單只剩一項，被當成壞掉。這就是規格第 8 條的由來。

### Esc 要不要順便清空

APG 允許在清單收著時用 Esc 清空輸入框，官方範例也這樣做。這個選單會放進對話框，Esc 在那裡的意思是「關掉」。同一個鍵做兩件事，使用者按第二下時猜不到會發生哪一件，所以不做。如果選單放在獨立的搜尋頁，我會改成照官方範例。

## 60 間要不要最佳化

`speed.ts` 用正式版 React、CPU 放慢四倍，量按一次 ↓ 到版面算完的時間（你的數字會不同）：

```bash
node practice-d/speed.ts
```

| 寫法 | 60 間 | 1000 間 | 選項的 DOM |
|---|---|---|---|
| 參考解答 | 約 1–2 ms | 約 8–12 ms | 沿用 |
| 選項元件定義在元件裡面 | 約 9–11 ms | 約 120–140 ms | 全部重建 |

參考解答每按一次就把 60 個選項的描述重新算一遍，沒有任何記憶化。放慢四倍也才一兩毫秒，離 50 毫秒的長任務門檻（[Ch 3](./03-event-loop.md)）很遠。到了 1000 間仍然不用處理。這時加 `memo`，得到的是更多要維護的程式。

真正會卡的是第二列。它和解答只差一個地方：

```tsx
export function Picker<T>(…) {
  const Item = (p: ComponentProps<"li">) => <li {...p} />;   // 每次渲染都是新的函式
```

React 用型別判斷是不是同一個東西（[Ch 13](./13-mini-react-reconciliation.md)）。每次渲染的 `Item` 都是不同的函式，於是全部拆掉重建。同樣 1000 間，慢了十倍以上。所以檢查器不量時間，它數「按一次動到 DOM 幾處」：重建的寫法 60 間就是 124 處，解答是個位數，每次跑都一樣。

## 測試用例

| 操作 | 預期 | 說明 |
|---|---|---|
| Tab 進來，再 Tab 一次 | 清單沒打開；焦點到下一個欄位 | 展開按鈕不佔一站 |
| ↓、↓、Enter | `Tokyo`，游標在字尾，表單沒有送出 | |
| 再按一次 Enter | 表單送出一次 | |
| 打 `tok`、Enter、Enter | 沒有選到任何東西，也沒有送出 | 字還沒定案 |
| 已選 Tokyo，打 `seo` 就 Tab | 回到 `Tokyo`，`onChange` 沒被呼叫 | |
| 已選 Tokyo，打 `seoul` 就 Tab | `Seoul` | 完整名稱視為選取 |
| 打 `ｔａｉ`（全形） | Taipei | |
| 打 `視訊` | Tokyo | 比對的是設備 |
| 組字到「ㄕˋ」 | 仍列出三間，結果數不變 | 直接篩選會閃過「沒有符合的會議室」 |
| 組字中按 ↓、Enter、Esc | 選單完全沒有反應 | |
| 定字後才來的 Enter（229） | 清單還開著，沒有選取 | Safari 的順序 |
| 停在 Tokyo 時，最前面多了 Osaka | 仍停在 Tokyo | 存位置的寫法會跳到 Taipei |
| 停在 Tokyo 時，Tokyo 被移除，再按 Enter | 沒有選取 | |
| 外面不收 Tokyo | 顯示原本的 Taipei | |
| 打 `zzz` | 沒有清單，看得見「沒有符合的會議室」 | |
| 連按 ↓ 到 Room 30 | 那一項在可見範圍內 | |
| 換成英文 | `2 rooms`、`1 room`，元件內沒有中文 | |

### 檢查器自己可靠嗎

```bash
node practice-d/teeth.ts          # 每種壞法只跑指定的那一項
node practice-d/teeth.ts --full   # 每種壞法都跑全部，約一分鐘
```

**該紅的有沒有紅。** 把解答弄壞 22 種，每一種都指定應該由哪一項發現：

```text
只看 isComposing
  組字剛結束的那一下 Enter（Safari 的順序）不算數｜定字之後才來的 Enter：選項要 ["Tokyo"]，得到 []；清單開著要 true，得到 false
停在第幾項，存的是位置
  清單開著時資料變了｜最前面多了一間：停在要 "Tokyo"，得到 "Taipei"
22 種壞法都抓得到
```

其中 20 種是行為，**axe 只發現 1 種**（沒有結果時 `aria-expanded` 仍是 `true`）。連「只換顏色、沒說停在哪」這種讓志明完全不能用的錯，axe 都沒有意見。Ch 22 的分界在這裡更明顯：會隨操作改變的東西，要自己按給它看。

反方向也會出現：`npx oxlint practice-d/solution` 對全綠的解答報 5 項，都是「`<li>` 不該有互動角色」「請改用 `<select>`、`<option>`」這一類。它看不到你已經排除原生元素的理由，要由人判斷。

**不該紅的有沒有紅。** 兩份正確但寫法不同的版本要全綠：

```text
兩種正確的寫法：全綠
  alt/Picker.tsx
  清單搬到 body 底下、重新打開從選過的那項開始、篩選用 useDeferredValue
```

`alt/` 用 reducer、清單一直在頁面上只是藏起來、到底停住、朗讀延後 100 毫秒。這一步兩次抓到東西，方向相反：

- **檢查器太嚴**。清單搬到 `<body>` 底下時，axe 報了 `region`：內容不在任何地標裡。那是 axe 的最佳實務建議，不是 WCAG 條文，而把彈出層搬出去是很多函式庫的做法。我把 axe 的範圍改成只跑 WCAG 的規則。
- **「正確的寫法」其實不正確**。我替 `alt/` 的按鈕用 `title` 命名，檢查器說找不到按鈕。按鈕裡已經有「▾」這個字，名稱就是它，`title` 排在後面。這次該改的是 `alt/`。

如果只有解答一份、而且第一次就全綠，這兩件事都不會知道。

**已知的漏洞。** 下面這些我故意弄壞過，28 項仍然全綠：

- 拿掉 `autoComplete="off"`，瀏覽器自己的建議可能蓋住清單。
- 不管修飾鍵：帶著 Shift 或 Cmd 的方向鍵也被選單拿走。
- 兩項名稱相同時，打完整名稱就直接選第一個。

另外這些完全沒有測，全綠也不能代表它們沒問題：

| 沒測的事 | 為什麼重要 | 怎麼補 |
|---|---|---|
| 真的輸入法 | 模擬發出的事件順序是我照規格與錯誤單排的 | 用注音、拼音、日文各打一次，按 ↓ 選候選字，再按 Enter |
| 真的報讀軟體 | 屬性正確，不代表唸得出來、唸得清楚 | VoiceOver 與 NVDA 各走一遍，請平常在用的人試 |
| Safari、Firefox、手機 | 組字順序、觸控、虛擬鍵盤都不同 | 至少在 Safari 重做組字那幾項 |
| 清單被裁掉 | 選單靠近視窗底部，或放在會捲動的容器裡 | 見延伸挑戰 |
| 切到別的視窗 | 輸入框會失去焦點，打到一半的字可能被還原 | 先決定你要哪一種行為 |

模擬組字用的是 Chromium 除錯協定的 `Input.imeSetComposition`，和[練習 A](./practice-a-vanilla-board.md) 相同。檢查器會先確認頁面真的收到 `isComposing` 為 `true`、`keyCode` 是 229 的按鍵，否則「沒有誤觸發」可能只是事件根本沒有送到。

## 延伸挑戰（加分）

- **補一個洞**：替檢查器加一項「Shift＋Home 是選取文字，停著的那一項不動」。先讓解答通過，再刪掉 `pressed` 裡檢查修飾鍵的那一行，確認它會變紅。兩邊都做到才算數。
- **放進訂房表單**：用它取代 [Ch 21](./21-forms.md) 表單裡的會議室 `<select>`。表單靠 `FormData` 拿值，選單的值要怎麼交出去？伺服器說會議室有錯時，`aria-describedby` 該由誰加？
- **不被裁掉**：用 popover 讓清單進到最上層，用 anchor positioning 跟著輸入框走，下方空間不夠時翻到上面。兩者的支援時間不同，先決定舊瀏覽器看到什麼。
- **從伺服器搜尋**：選項改成每次向後端要。讀取中要說什麼、舊的回應晚到怎麼辦？讀完 [Ch 25](./25-async-race-conditions.md) 再動手。

## 自我檢核

- [ ] `node practice-d/check.ts practice-d/my-picker` 顯示 28/28 通過
- [ ] 能說出什麼時候該用 `<select>`，什麼時候才值得做這個元件
- [ ] 能解釋為什麼選單用 `aria-activedescendant`，排程格用 roving tabindex，以及前者要自己多做哪件事
- [ ] 能畫出組字結束時兩種事件順序，並說明少檢查 229 會看到什麼症狀
- [ ] 能指出規格裡哪些來自 APG、哪些是產品決定，並替 Tab 的行為提出一個反對理由
- [ ] 有人說「檢查器全綠、axe 零違規，可以上線」，能說出還有哪三件事沒有人確認過
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自的取捨

選單的選項到目前為止都已經在手上。真實的畫面要等後端，而且等的時候使用者不會停手：換了一天，又換一天，先問的那個答案最後才到。

→ [Ch 25 — 非同步與競態：後到的不一定是新的](./25-async-race-conditions.md)
