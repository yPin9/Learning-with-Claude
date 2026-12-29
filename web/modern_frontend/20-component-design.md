# Ch 20 — 元件設計：組合、控制權與介面

> **目標**：把一個塞滿開關的元件改寫成組合式，讓錯的用法編不過；設計元件時能決定誰擁有狀態、外面可以改到哪裡，也能判斷什麼時候根本不該抽成元件。

> **環境**：`lab/ch20/`、React 19.3.1、TypeScript 7.1.2、Chromium 161。行為實驗用開發版加 `StrictMode`，另外標明的除外。

## 為什麼需要這個？

排程板需要一個對話框，確認「真的要取消這場會議嗎？」。第一版只有標題、內容和兩顆按鈕。接著需求一個一個來：

- 刪除類的動作要紅色按鈕，加上 `danger`。
- 說明很長，加上 `wide`、`scrollable`，手機上再加 `fullscreen`。
- 等後端回應時不能再按，加上 `loading`。
- 公告不需要按鈕，加上 `showFooter`。有一處只要一顆，再加 `showCancel`、`showConfirm`。
- 有人誤觸背景就關掉了，加上 `closeOnBackdrop`、`closeOnEsc`……

每一個都有道理，每一次審查都通過。最後它有十四個布林。`combos.ts` 把每一種組合都真的畫一次：

```bash
node ch20/combos.ts
```

```text
14 個布林：16384 種組合，打開的有 8192 種，畫出 825 種不同的結果
  沒有辦法關掉 2304 種，報讀軟體唸不出名稱 6144 種
```

八千多種打開的寫法，實際只有 825 種長相，代表多數組合裡有些開關根本沒有作用（設了 `showTitle` 卻關掉 `showHeader`）。更麻煩的是後半：超過四分之一的寫法會做出**關不掉的對話框**，四分之三沒有名稱。沒有任何型別錯誤，也沒有警告。

這和 [Ch 7](./07-narrowing.md) 的布林狀態是同一種病，差別在受害者：那裡是寫元件的人自己，這裡是**每一個使用元件的人**。元件的 props 就是一份 API，會有人依照它能寫出來的方式去用它。

## 先建立直覺

想像兩種賣便當的方式。

**勾選單**：一張紙，十四個格子。飯減半、不要蔥、加蛋、蛋不要熟、醬另外放、不要湯、湯換飲料……新需求來了就多印一格。勾「不要湯」又勾「湯換飲料」怎麼辦？廚房自己猜。

**自助夾菜**：給你一個有分隔、有蓋子的盒子，菜自己夾。店家只堅持兩件事：盒子一定有蓋子，結帳一定要秤重。沒有人需要「不要蔥」這個選項，不夾就好。

```
 設定式                              組合式
 <Dialog danger showFooter           <Dialog title="取消週會？" onClose={…}>
   showCancel={false} … />             <p>同事會收到通知。</p>
      │                                <DialogActions> … </DialogActions>
      ▼                              </Dialog>
 元件內部用 if 猜你要什麼              你直接放你要的東西
```

類比失準的地方：自助餐的菜色是固定的。組合式元件的 `children` 什麼都能放，包括放錯的東西，所以「一定要有」的部分不能交給客人夾。

## 核心：必須有的做成 props，其餘交給 children

改寫後的 `Dialog` 剩五個 props：

```tsx
export type Dismiss = "anywhere" | "esc" | "buttons";

type Props = {
  title: string;                          // 必填。忘記給名稱就編不過
  onClose: () => void;                    // 必填。外面一定要處理關閉
  size?: "normal" | "wide" | "full";      // 三選一，取代 wide 與 fullscreen
  dismiss?: Dismiss;                      // 三選一，取代兩個 closeOn…
  children: ReactNode;
};
```

用起來是這樣：

```tsx
<Dialog title="取消週會？" onClose={close}>
  <p>同事會收到通知。</p>
  <DialogActions>
    <Button onClick={close}>保留</Button>
    <Button tone="danger" aria-disabled={pending} onClick={remove}>取消預約</Button>
  </DialogActions>
</Dialog>
```

```text
改寫後：9 種組合，打開的有 9 種，畫出 9 種不同的結果
  沒有辦法關掉 0 種，報讀軟體唸不出名稱 0 種
```

十四個開關去了哪裡？

| 原本 | 現在 | 理由 |
|---|---|---|
| `showTitle`、`showHeader`、`showCloseButton` | 拿掉，一定有 | 名稱與離開的路不是選項 |
| `showFooter`、`showCancel`、`showConfirm`、`confirmLabel` | `children` | 要幾顆按鈕，放幾顆 |
| `danger`、`loading` | 移到 `Button` | 那是按鈕的事，對話框不必知道 |
| `wide`、`fullscreen` | `size` | 互斥的東西用一個值表達 |
| `closeOnEsc`、`closeOnBackdrop` | `dismiss` | 同上。原生元素也只支援這三種 |
| `open` | 拿掉 | 要開就渲染它，見下方 |
| `scrollable` | 拿掉 | CSS 的事，內容太長就捲動 |

設計時對每個 prop 問三個問題：

1. **不給會壞掉嗎？** 會，就做成必填，或直接內建。
2. **它和別的 prop 互斥嗎？** 是，就合併成一個有名字的選擇。
3. **它在描述裡面要放什麼嗎？** 是，就改成 `children`。

`showSomething` 是最好認的訊號：外面已經決定要不要這塊東西，卻得透過一個布林請元件代勞。

### 讓錯的用法編不過

`usage.tsx` 故意寫錯五次，每一行都標了預期的錯誤代碼，由 [Ch 6](./06-structural-typing.md) 的放大鏡核對：

```tsx
<Button icon="✕" />                                          // 錯 TS2322：少了 label
<Button icon="✕" label="關閉">關閉</Button>                   // 錯 TS2322：有圖示就不收文字
<Button tone="super">送出</Button>                            // 錯 TS2322：沒有這種
<Dialog onClose={close}>內容</Dialog>                         // 錯 TS2741：少了 title
<Dialog title="…" size="wide" fullscreen onClose={close} />   // 錯 TS2322：沒有 fullscreen
```

前兩行用的是可辨識聯集的變形。[ux_leadership Ch 28](../../product/ux_leadership/28-design-tokens-components.md) 留下一個漏洞：按鈕只放 `✕`，報讀軟體唸不出意義，函式卻無從拒絕。型別可以：

```tsx
type Content =
  | { children: ReactNode; icon?: never; label?: never }   // 有字，不用另外取名
  | { icon: ReactNode; label: string; children?: never };  // 只有圖示，一定要給名稱
```

> **語法速讀**：`icon?: never` 的意思是「這個欄位可以不寫，寫了就錯」。沒有它，兩種形狀的欄位混著寫也會通過。

錯誤訊息直接說 `Property 'label' is missing`，使用的人不必翻文件。型別擋不住的也要知道：`<Button>✕</Button>` 仍然編得過，因為 `✕` 是文字。

## 用原生的 `<dialog>`，與一個只在開發版出現的錯

對話框要做對很多事：背後的內容不能點、不能 Tab 進去；按 Esc 要關；關掉之後焦點要回到原本的按鈕；要蓋在所有東西上面。`<dialog>` 搭配 `showModal()` 全部內建，不用函式庫。

它的麻煩在於「開著」是 DOM 自己的狀態，而我們希望由 React 決定。最少問題的寫法，是**掛上就打開、拿掉就關閉**：

```tsx
export function Dialog({ title, onClose, size = "normal", dismiss = "esc", children }: Props) {
  const ref = useRef<HTMLDialogElement>(null), id = useId();
  useEffect(() => { // 外部系統：瀏覽器的最上層（top layer）與焦點
    const d = ref.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog ref={ref} className={`dialog ${size}`} aria-labelledby={id} closedby={CLOSED_BY[dismiss]}
            onClose={(e) => { if (!e.currentTarget.open) onClose(); }}>
```

外面寫 `{open && <Dialog …/>}`，開著與否的來源只有一個。拿掉 `open` 這個 prop 還有附帶的好處：每次打開都是新的元件，裡面表單的 state 自然是空的（[Ch 16](./16-where-state-lives.md)）。

`useId()` 產生整頁不重複的 id。寫死 `id="dialog-title"` 的話，兩個對話框同時存在就會連到錯的標題。

`closedby` 是 2026-12 才進入所有主要瀏覽器的屬性，值就是「點哪裡可以關」。不支援的舊瀏覽器會忽略它，`showModal()` 打開的對話框退回「可以按 Esc」。

```bash
node ch20/behave.ts
```

```text
anywhere：點外面關閉、Esc關閉、✕關閉；onClose 3 次
esc：點外面沒反應、Esc關閉、✕關閉；onClose 2 次
buttons：點外面沒反應、Esc沒反應、✕關閉；onClose 1 次
```

腳本同時確認每次關閉後，焦點都回到打開它的那顆按鈕。這件事沒有寫任何程式，是瀏覽器做的。

### `onClose` 裡那個奇怪的判斷

為什麼要檢查 `e.currentTarget.open`？收到關閉事件，不就是關了嗎？拿掉它看看：

```text
onClose 不檢查，開發版：一打開就不見，onClose 1 次
onClose 不檢查，正式版：開著，onClose 0 次
```

[Ch 15](./15-render-and-commit.md) 講過，`StrictMode` 在開發版會讓 effect 走一遍「執行、清理、再執行」。套進來是打開、關閉、再打開，全部同步完成。但 `close` **事件**是排進佇列、稍後才送出的。等它送到，對話框早就重新打開了，`onClose` 卻把外面的 state 設回關閉。

```
effect   showModal() ─▶ close() ─▶ showModal()
                          │  排進佇列
                          └────────────────────▶ close 事件：對話框現在是開著的！
```

這類錯誤的通則是：**事件說的是「發生過」，不是「現在是」**。收到事件時重新看一次現況，比較可靠。正式版剛好不會發作，但只要有人在同一輪裡先關再開，同樣的問題就會出現。`StrictMode` 的重複呼叫讓它提早現形。

## 誰擁有狀態：受控、不受控、兩者皆可

會議長度的選擇器：30、60、90 分。目前選了哪個，由誰記？

- **不受控**：元件自己記。使用的人最省事，`<Length defaultValue={30} />`。
- **受控**：外面記，元件只負責顯示與回報，`<Length value={n} onChange={setN} />`。外面可以拒絕、可以改。

共用元件常常兩種都要。最直覺的寫法是把 `value` 抄進自己的 `useState`，而它是錯的。實驗裡外面規定最長 60 分，超過就不接受：

```text
useControllable：按 90 被拒絕後顯示 30 分，外面設成 60 後顯示 60 分
抄進 state：按 90 被拒絕後顯示 90 分，外面設成 60 後顯示 90 分
```

抄寫版顯示 90 分，外面記的是 30 分，送出時訂的會是 30 分。它**看起來受控，其實沒在聽**。

正確的版本只有十行，關鍵是不抄：

```ts
export function useControllable<T>({ value, defaultValue, onChange }: Options<T>): [T, (next: T) => void] {
  const [own, setOwn] = useState(defaultValue);
  const controlled = value !== undefined;
  function set(next: T) {
    if (!controlled) setOwn(next);
    onChange?.(next);                       // 兩種情況都通知
  }
  return [controlled ? value : own, set];   // 有給就用外面的，不留副本
}
```

它用 `undefined` 判斷「外面有沒有給」。這是 React 對 `<input value>` 的慣例，也帶來一個陷阱：

```text
value 從 undefined 開始：一開始 30 分，按 90 顯示 90 分，外面設成 60 顯示 60 分，外面設回 undefined 顯示 90 分
```

最後一步，外面想「清除選擇」，傳了 `undefined`。元件解讀成「外面不管了」，把很久以前自己記的 90 翻出來。資料還沒載入時傳 `undefined`、載入後傳真的值，也會在途中換手。

規則是：**一個實例從頭到尾只能是其中一種；「沒有選」用 `null` 或空字串表示，不用 `undefined`**。React 的 `<input>` 遇到這種切換，開發版會在主控台警告；自己寫的元件要自己想到。

該選哪一種？元件只用在一個地方，就只做受控，最簡單。做成共用元件、而且真的有兩種使用者，才值得兩者皆可。

## 一組合作的元件：複合元件

`<select>` 和 `<option>` 是最早的複合元件（compound components）：分開寫，一起運作。自己做一組選項時，外層怎麼把「目前選了誰」交給裡面？

舊的做法是外層掃過 `children`，用 `cloneElement` 替每一個孩子複製一份、塞進 props。直到有人為了排版包了一層：

```tsx
<Choices legend="會議長度">
  <Choice value="30">30 分</Choice>
  <div><Choice value="60">60 分</Choice></div>
</Choices>
```

```text
複製：點 60 分之後，選到的是 30
context：點 60 分之後，選到的是 60
```

複製版只認得直接的孩子，它把 props 塞給了那個 `<div>`，真正的選項什麼都沒拿到，點了沒反應，也沒有錯誤訊息。React 文件把 `cloneElement` 標成少用、容易寫出脆弱程式的 API。

用 context 傳，中間隔幾層都沒關係：

```tsx
export function Choice(p: { value: string; children: ReactNode }) {
  const group = use(GroupContext);
  if (!group) throw new Error("<Choice> 要放在 <Choices> 裡面");
  …
}
```

> **語法速讀**：`use(Context)` 和 `useContext(Context)` 讀到的東西一樣，差別是 `use` 可以寫在 `if` 後面。

這裡的 context 只在這一組裡面流動，讀的人少，[Ch 18](./18-context-external-store.md) 擔心的大範圍重跑不會發生。放錯位置就丟錯，比默默沒作用好找。

## 只給行為，不給外觀：headless

有些需求外觀差很多，規則卻相同。選一段時間：第一下是起點，第二下是終點，往回點也算。排程板的格子和手機上的清單都要用。

把規則抽成一個 hook，外觀完全不管：

```tsx
export function next(range: Range, time: string): Range {
  if (!range || range.to !== null) return { from: time, to: null };   // 沒選過，或上一段已選完
  return time < range.from ? { from: time, to: range.from } : { from: range.from, to: time };
}

export function useRange() {
  const [range, setRange] = useState<Range>(null);
  return {
    range,
    clear: () => setRange(null),
    itemProps: (time: string) => ({ "aria-pressed": inside(range, time), onClick: () => setRange((r) => next(r, time)) }),
  };
}
```

使用的人把 `itemProps(time)` 展開到任何可以按的元素上：

```tsx
<button className="slot" aria-label={t} {...board.itemProps(t)} />     // 格子
<li><button {...list.itemProps(t)}>{t}</button></li>                  // 清單
```

```text
格子：先點 15:00 再點 14:00，選到 14:00、14:30、15:00；清單：點 14:30，選到 14:30
```

三層分得很清楚：`next` 是純函式，不用瀏覽器就能測；`useRange` 加上 state；畫面是使用者的。`itemProps` 把狀態和 `aria-pressed` 綁在一起給，外觀怎麼換，報讀軟體都聽得到。

「呼叫兩次就有兩份各自的狀態」也值得注意。hook 共用的是邏輯，不是資料。要共用資料，得把 state 往上提。

這也是許多無外觀函式庫的形狀。它們難的部分在鍵盤與焦點，[Ch 22](./22-accessible-widgets.md) 和[練習 D](./practice-d-room-picker.md) 會做到。

## 底層機制：外面給的 props，誰蓋過誰

共用元件通常會把沒用到的 props 往下傳，否則每多一個 `data-…` 或 `title` 都要回來改。JSX 的展開就是物件展開，**寫在後面的贏**：

```tsx
export function Button({ children, icon, label, tone = "normal", className, onClick, ...rest }: ButtonProps) {
  function click(e: MouseEvent<HTMLButtonElement>) {
    if (rest["aria-disabled"] === true || rest["aria-disabled"] === "true") return e.preventDefault();
    onClick?.(e);
  }
  return (
    <button type="button" {...rest} aria-label={label}
            className={["button", tone, className].filter(Boolean).join(" ")} onClick={click}>
      {icon ?? children}
    </button>
  );
}
```

每個屬性的位置都是一個決定：

| 屬性 | 位置 | 意思 |
|---|---|---|
| `type="button"` | `rest` 前 | 預設值，外面可以改成 `submit` |
| `aria-label`、`onClick` | `rest` 後 | 元件的保證，外面蓋不掉 |
| `className` | 取出來合併 | 兩邊都要。誰贏仍由樣式表決定（[Ch 19](./19-css-strategies.md)） |

`onClick` 若不取出來，外面傳進來的會整個取代元件自己的，`aria-disabled` 的檢查就消失了。審查共用元件時，先找 `{...rest}` 在哪一行，再看它後面有什麼。

`ref` 也在 `rest` 裡。React 19 起它是一般的 prop，會跟著傳到 `<button>`，型別由 `ComponentPropsWithRef<"button">` 帶進來，不需要另外包裝。

### 沒有外層標籤，也能拿到裡面的 DOM

有時元件回傳好幾個並列的元素，沒有單一的 DOM 可以指。以前得多包一層 `<div>`，然後版面就跑掉。React 19.3 起，`Fragment` 可以收 `ref`：

```tsx
const ref = useRef<FragmentInstance>(null);
return <Fragment ref={ref}>{children}</Fragment>;     // ref.current.focus() 會往裡面找第一個能停的
```

```text
Fragment ref：焦點在 #title，輸入框的祖先有 1 層
```

它給的不是 DOM 節點，是一個有限的物件：能移焦點、加監聽、量位置、接上 `IntersectionObserver`，不能改內容。元件因此可以操作孩子，又不會依賴孩子長什麼樣子。

## 多型 `as`：代價不在你以為的地方

設計系統常有「長得像按鈕的連結」。流行的做法是一個元件加上 `as`：

```tsx
<Box as="a" href="/rooms">會議室</Box>
<Box as="button" href="/rooms">送出</Box>      // 錯 TS2322：button 沒有 href
```

型別要跟著 `as` 的值改變，寫起來是一個泛型。常聽到的批評是它會拖慢型別檢查。我們量了：

```bash
node ch20/cost.ts
```

```text
直接寫 <a>、<button>：每多用 200 次，型別實例化多 8000 次
兩個元件，共用 class：每多用 200 次，型別實例化多 0 次
一個元件，多型 as：每多用 200 次，型別實例化多 1400 次
```

這個寫法在 TypeScript 7.1 上，做的型別工作比直接寫原生標籤還少。更複雜的多型型別可能不同，但「慢」不該是反對它的預設理由。真正的代價在別處：

- **元件內部失去檢查**。標籤變成變數，型別是 `ElementType`，什麼 props 都收。`<Tag hreff={3} onclick="save()" />` 編得過，`as.tsx` 的最後一行就是證據。
- **行為不會跟著標籤換**。按鈕要 `type="button"` 和 `aria-disabled` 的處理，連結都不要。一個元件服務兩種標籤，裡面會再長出 `if`。
- **`as="div"` 也編得過**。加上 `onClick` 就是 FE-11 的翻版。

連結帶你去別的地方，按鈕在這裡做一件事，兩者對鍵盤、右鍵選單、報讀軟體都不一樣。共用的部分往往只有外觀，那就共用一個 class，做成兩個元件。

## 對比與取捨

| 做法 | 使用的人控制 | 元件保證 | 適合 |
|---|---|---|---|
| 設定式（一堆 props） | 元件列出來的選項 | 外觀一致 | 變化少、內容是資料，例如長條圖 |
| 組合式（`children`） | 裡面放什麼、順序 | 外框、名稱、離開的路 | 對話框、卡片、版面 |
| 複合元件＋context | 每一塊的位置 | 彼此的合作 | 分頁、選項組、選單 |
| headless hook | 全部的外觀 | 規則與狀態 | 外觀差異大、邏輯難 |

往下走，自由越多，元件能保證的越少。設定式不是壞的做法：如果內容都來自同一份資料、變化就那幾種，`<Chart data={…} kind="bar" />` 比要人自己組座標軸好。問題只出在用布林描述結構。

## 踩雷集錦

1. **看到兩段像的程式就抽成元件**：它們可能只是剛好現在一樣。Sandi Metz 的說法是「重複比錯的抽象便宜得多」，文中描述的惡化過程，正是本章開頭那串參數。等到第三次出現，並且看得出共同的**理由**，再抽。
2. **不敢拆掉錯的抽象**：把元件的內容貼回每個使用的地方，各自刪掉用不到的分支，再看還剩什麼真的相同。十四個開關就是這樣拆的。
3. **把 `value` 抄進 `useState` 做受控**：外面的改變與拒絕都不會反映。
4. **用 `undefined` 代表「沒有選」**：受控元件會突然變成不受控。
5. **每個地方都包一層自己的元件**：`<MyDiv>`、`<Text>` 之類只換個名字的包裝，讀的人要多跳一層，什麼保證也沒有多。
6. **為了一處需要，在共用元件加一個 prop**：先問那一處能不能用組合、或自己寫一個。共用元件的 props 只會變多，因為沒有人知道刪掉會影響誰。

## 進階：再往深一層

### 元件的 API 也有相容性

元件被三十個地方使用之後，它就和後端 API 一樣：改名、換預設值都是破壞性變更。預設值尤其危險，因為型別不會變、編譯會過，行為卻全部換了。要換預設值，先把舊值明寫在每個使用處，再改預設，再逐一刪掉。套件之間怎麼協調版本，見 [Ch 43](./43-monorepo-microfrontends.md)。

### 逃生口要明講

再好的元件都會遇到沒想到的需求。沒有出口，趕著上線的人會整個繞過去。出口有等級：開放一個 CSS 變數，影響最小；開放 `className`，內部結構就成了別人依賴的東西；開放 `renderHeader` 這種函式，等於把一塊讓出去。從最小的開始給，並且知道給出去就收不回來。

### 把函式當 children

`{(range) => <p>…</p>}` 叫 render prop。hook 出現之後它少了很多，但有一種情況仍然合適：元件要決定**在哪裡、畫幾次**，例如虛擬捲動的清單只畫看得到的那幾列（[Ch 38](./38-performance-profiling.md)），內容由外面決定。

## 動手練習

1. **加一個需求**。產品說：「刪除重複會議時，對話框要多一個選項，『只刪這一次』或『之後全部』。」用現在的 `Dialog` 寫出來。`Dialog` 需要改嗎？

   <details>
   <summary>參考解答</summary>

   不用改。

   ```tsx
   <Dialog title="取消週會？" onClose={close}>
     <Choices legend="範圍"><Choice value="one">只刪這一次</Choice><Choice value="all">之後全部</Choice></Choices>
     <DialogActions>…</DialogActions>
   </Dialog>
   ```

   不過 `Choices` 目前自己記選了什麼，外面拿不到。給它加上 `value`、`defaultValue`、`onChange`，用 `useControllable` 接起來。換成十四個開關的版本，這個需求會是第十五個。

   </details>

2. **弄壞它**。把 `Button` 裡的 `{...rest}` 移到最後一個屬性。哪兩個保證會消失？`usage.tsx` 的檢查抓得到嗎？

   <details>
   <summary>參考解答</summary>

   這個元件把 `onClick`、`className`、`label` 都取出來了，不在 `rest` 裡，所以移到最後暫時**沒有**東西壞掉。真正失去的是防線：之後有人新增一個寫死的屬性、忘記從 props 取出，外面就能蓋掉它。`aria-label` 已經用 `Omit` 從型別排除，但從 JavaScript 或 `as` 斷言進來的就會蓋過 `label`。

   型別檢查不會變紅，因為兩種順序的型別相同。這種保證要靠測試：渲染時硬塞一個 `aria-label`，斷言名稱仍是 `label`。

   </details>

3. **審查**。下面的元件有哪些問題？你會怎麼改 props？

   ```tsx
   function RoomCard({ room, isCompact, isSelected, isDisabled, hideCapacity, showBookButton, onBook, onClick }: Props)
   ```

   <details>
   <summary>參考解答</summary>

   - `hideCapacity`、`showBookButton` 在描述結構，改成 `children` 或 `actions={…}`。
   - `onBook` 只有在 `showBookButton` 為真時有意義，型別沒有說。兩個都交給使用的人自己放按鈕，問題一起消失。
   - `isSelected` 和 `isDisabled` 同時為真是什麼？先問產品有沒有這種狀態。
   - 整張卡片可以點，裡面又有按鈕，等於互動元素包著互動元素，鍵盤與報讀軟體會混亂。卡片用連結包住名稱就好。
   - `isCompact` 留著可以，但若只是「窄的時候」，用 Ch 19 的容器查詢，連 prop 都不用。

   </details>

## 本章重點整理

- 布林 props 每多一個，寫法加倍；用必填、三選一和 `children` 把沒有意義的組合拿掉。
- 名稱、離開的路這種保證，內建在元件裡，不做成選項。
- 受控就完全聽外面的，不留副本；「沒有選」用 `null`。
- 複合元件用 context 溝通，`cloneElement` 隔一層就斷。
- 重複比錯的抽象便宜。先等到看得出共同的理由。

## 自我檢核

- [ ] 能拿一個現有的共用元件，數出有幾種寫法、其中幾種沒有意義
- [ ] 能寫出「只有圖示就必須給名稱」的型別
- [ ] 能解釋抄寫 `value` 的元件為什麼看起來受控、其實不是
- [ ] 看到 `{...rest}`，能說出外面可以蓋掉哪些屬性
- [ ] 能舉出一個不該抽成共用元件的例子，並說出理由

## 延伸閱讀

- **[Passing Props to a Component](https://react.dev/learn/passing-props-to-a-component)** — React 官方文件
  - **讀哪裡**：「Forwarding props with the JSX spread syntax」與「Passing JSX as children」
  - **學到什麼**：官方對展開 props 的保留態度，以及把 `children` 想成「洞」的說法
  - **前提知識**：無
- **[cloneElement](https://react.dev/reference/react/cloneElement)** — React 官方文件
  - **讀哪裡**：「Alternatives」三節
  - **學到什麼**：同一個需求用 render prop、context、自訂 hook 各寫一次的對照
  - **前提知識**：讀完複合元件那一節
- **[The Wrong Abstraction](https://sandimetz.com/blog/2016/1/20/the-wrong-abstraction)** — Sandi Metz（2016）
  - **讀哪裡**：整篇，五分鐘
  - **學到什麼**：錯的抽象如何一步一步形成，以及往回走的三個步驟
  - **前提知識**：無，與語言無關
- **[`<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)** — MDN
  - **讀哪裡**：`closedby` 屬性與「Accessibility」
  - **學到什麼**：三種關閉方式的定義、初始焦點該放哪裡
  - **前提知識**：基本 HTML

對話框、按鈕、選項都有了，接著要把它們放進一件每天發生幾十次的事：填一張表、送出、等結果。

→ [Ch 21 — 表單：Actions、驗證與錯誤對應](./21-forms.md)
