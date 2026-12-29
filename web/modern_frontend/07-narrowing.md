# Ch 7 — 窄化與可辨識聯集：讓不可能的狀態寫不出來

> **目標**：能用可辨識聯集描述一塊畫面的所有狀態，讓編譯器在新增狀態時列出要改的地方，並知道窄化在哪三種情況會失效。

> **環境**：`lab/`、TypeScript 7.1.2、Node 26.11。重跑全部輸出：`bash ch07/run.sh`，約兩秒。

## 為什麼需要這個？

打開排程板的 `app/src/useBookings.ts`，狀態是這樣開始的：

```ts
const [bookings, setBookings] = useState<Booking[]>([]);
```

一開始是空陣列。右下角「這天由我訂的」清單看到空陣列，就顯示「沒有」。網路慢的時候，怡君打開頁面，畫面先告訴怡君今天一筆都沒訂，半秒後又冒出「供應商來訪」。

「還沒載入」和「載入完了，真的沒有」是兩件事，程式卻用同一個值表示。如果請求失敗呢？還是空陣列，還是「沒有」。

很自然的補救是加旗標：`loading`、`failed`、再加一個 `refreshing`。旗標愈加愈多，它們之間的關係只存在於寫程式的人腦中。這一章先讓你看旗標會長出什麼怪東西，再換一種寫法，讓怪東西連寫都寫不出來。

## 先建立直覺

四個獨立的開關，各管一盞燈。開關之間互不相識，你可以讓「載入中」和「失敗」同時亮著。

換成一個旋鈕，上面刻著四格：載入中、完成、更新中、失敗。轉到哪一格，就是哪一格，沒有「兩格同時」這種位置。

```
四個布林                          一個聯集

[ ] 載入中   [x] 失敗               ┌─ 載入中
[ ] 更新中   [x] 有資料             ├─ 完成
                                 ◉ ┼─ 更新中（旋鈕一次指一格）
                                   └─ 失敗
2 × 2 × 2 × 2 = 16 種                 1 + 1 + 1 + 1 = 4 種
```

算術也說明了差別：獨立的布林是**相乘**，聯集是**相加**。

類比失準的地方：旋鈕只有位置，沒有內容。聯集的每一格還可以帶自己的資料，「完成」那格帶著預約清單，「失敗」那格帶著錯誤碼。這是它真正好用的原因。

## 先看旗標出錯的樣子

`ch07/flags.ts` 用最常見的寫法，每個旗標管自己那塊畫面：

```ts
export function draw(f: Flags): string {
  const parts: string[] = [];
  if (f.loading) parts.push("轉圈圈");
  if (f.failed) parts.push("載入失敗");
  if (f.refreshing) parts.push("更新中");
  if (f.hasData) parts.push("格子");
  return parts.join("＋") || "一片空白";
}
```

把 16 種組合全部畫一遍：

```text
16 種組合，設計過 4 種，沒人設計過 12 種：
  一片空白
  載入失敗＋格子
  更新中
  載入失敗＋更新中
  ...
```

十六分之十二沒有人設計過。你可能會說，這些組合實際上走不到。同一支程式接著走一遍很普通的流程：

```text
打開頁面 → 轉圈圈
請求失敗 → 載入失敗
按下重試 → 轉圈圈＋載入失敗
這次成功 → 載入失敗＋格子
```

第一次失敗、按重試、成功。最後畫面上有正確的格子，上面還掛著「載入失敗」。原因是重試時忘了把 `failed` 改回 `false`。

這種錯誤很難測到，因為要照特定順序操作才會出現。每多一個旗標，每個事件處理函式就多一個「要記得重設」的對象。

## 改成可辨識聯集

```ts
export type BoardState =
  | { status: "loading" }
  | { status: "ready"; bookings: Booking[] }
  | { status: "refreshing"; bookings: Booking[] } // 手上是舊資料，新的在路上
  | { status: "failed"; code: string };
```

每個成員都有一個同名的欄位 `status`，值是各不相同的字面值。這個欄位叫**辨識欄位**（discriminant），整個型別叫**可辨識聯集**（discriminated union）。

剛才的怪組合，現在寫不出來：

```ts
const both: BoardState = { status: "failed", code: "E-5000", bookings: [] }; // 錯 TS2353
const none: BoardState = { status: "ready" }; // 錯 TS2322
```

```text
ch07/state.ts(50,62): error TS2353: Object literal may only specify known properties, and 'bookings' does not exist in type '{ status: "failed"; code: string; }'.
ch07/state.ts(51,7): error TS2322: Type '{ status: "ready"; }' is not assignable to type 'BoardState'.
  Property 'bookings' is missing in type '{ status: "ready"; }' but required in type '{ status: "ready"; bookings: Booking[]; }'.
```

失敗又帶著預約，不行；完成卻沒有預約，也不行。注意編譯器的用詞：它先看 `status` 是 `"failed"`，認定你要寫的是失敗那一格，再用那一格的條件來檢查。

「忘記重設」這種錯誤也跟著消失。換狀態時是整個物件換掉，沒有殘留的旗標需要記得清。

用起來是這樣：

```ts
switch (s.status) {
  case "loading": return "轉圈圈";
  case "ready": return `格子（${s.bookings.length} 筆）`;
  …
}
```

在 `case "ready"` 裡可以直接讀 `s.bookings`，在 `case "loading"` 裡讀它會報錯。同一個變數 `s`，在不同的行有不同的型別。這是怎麼做到的？

## 底層機制：編譯器跟著程式流程走

[Ch 6](./06-structural-typing.md) 說型別是值的集合。編譯器逐行追蹤「走到這裡時，這個變數還可能是哪些值」，遇到條件判斷就把集合切小，這叫**窄化**（narrowing），背後的分析叫**控制流程分析**（control flow analysis）。

```ts
export function when(value: string | Date | null): string {
  const before = value;
  if (value === null) return "沒有時間";
  const afterNull = value;
  if (typeof value === "string") {
    const inside = value;
    return inside.slice(0, 5);
  }
  const rest = value;
  …
}
```

```text
ch07/narrow.ts:5  before: string | Date | null
ch07/narrow.ts:8  afterNull: string | Date
ch07/narrow.ts:11  inside: string
ch07/narrow.ts:15  rest: Date
```

畫成流程圖：

```
            string | Date | null
                    │
             value === null ?
           是 │            │ 否
          return      string | Date
                           │
                 typeof value === "string" ?
                  是 │              │ 否
                  string           Date
```

`if` 裡面有 `return`，走到下一行的就只剩另一邊。沒有任何標註告訴編譯器 `rest` 是 `Date`，它是一路刪到只剩這個。

這和其他語言的差別在於，你寫的是普通的 JavaScript 判斷，編譯器看得懂它們的意義。不必轉型，也不必宣告新變數。

### 編譯器看得懂的判斷

| 寫法 | 適合分辨 | 注意 |
|---|---|---|
| `typeof x === "string"` | 原始值 | `typeof null` 是 `"object"` |
| `x === null`、`x !== undefined` | 有沒有值 | `x == null` 同時涵蓋兩者 |
| `x instanceof Error` | class 的實例 | 從 JSON 解析來的物件不會是任何 class 的實例 |
| `"conflict" in x` | 有沒有某個欄位 | 欄位名稱打錯，不一定有錯誤 |
| `x.status === "ready"` | 可辨識聯集 | 辨識欄位要是字面值型別 |
| `if (x)` | 有沒有值，粗略版 | 連 `0`、`""` 一起排除 |

最後一列最常出事。`narrow.ts` 的 `spare(count)` 用 `if (count)` 判斷，否則的那一邊型別是：

```text
ch07/narrow.ts:34  falsy: number | undefined
```

`number` 還在，因為 `0` 也走這條路。編譯器提醒你的是：「否則」裡不只有「不知道」，還有「剩 0 間」。

`typeof null` 的坑，編譯器會攔：

```text
ch07/narrow.ts(41,81): error TS2769: No overload matches this call.
  The last overload gave the following error.
    Argument of type 'object | null' is not assignable to parameter of type 'object'.
      Type 'null' is not assignable to type 'object'.
```

照 Ch 6 的讀法，先看最後一行：`null` 混進來了。

## 窮舉檢查：讓編譯器列出要改的地方

三個月後，產品要支援離線：斷線時仍然顯示最後一次的資料。狀態多了一種 `offline`。專案裡哪些地方要跟著改？

`never` 是空集合。如果 `switch` 把每種狀態都處理完，走到 `default` 時集合已經刪光，剩下的就是 `never`。利用這一點：

```ts
export function assertNever(x: never): never {
  throw new Error(`沒有處理的狀態：${JSON.stringify(x)}`);
}
```

參數型別是 `never`，代表「正常情況下沒有任何東西傳得進來」。回傳型別 `never` 代表「這個函式不會正常返回」。漏處理任何一種狀態，剩下的就不是空集合，傳進去就報錯。

`state.ts` 用四種寫法處理狀態。`add-state.ts` 會複製一份、加上 `offline`、跑 `tsc`，看誰被點名：

```text
加上 offline 之後，tsc 新增的錯誤：
draw       TS2345: Argument of type '{ status: "offline"; bookings: Booking[]; since: string; }' is not assignable to parameter of type 'never'.
bookingsOf TS2366: Function lacks ending return statement and return type does not include 'undefined'.
ANNOUNCE   TS2741: Property 'offline' is missing in type '{ loading: string; ready: string; refreshing: string; failed: string; }' but required in type 'Record<"failed" | "loading" | "offline" | "ready" | "refreshing", string>'.
沒有任何提醒：canBook
```

| 函式 | 寫法 | 漏掉時誰發現 | 評語 |
|---|---|---|---|
| `draw` | `switch`＋`default: return assertNever(s)` | 編譯時；執行期也會丟錯 | 訊息最清楚，直接說漏了哪個 |
| `bookingsOf` | `switch` 沒有 `default`，標了回傳型別 | 編譯時 | 訊息要想一下；沒標回傳型別就失效 |
| `ANNOUNCE` | `Record<BoardState["status"], string>` | 編譯時 | 純對照時最短 |
| `canBook` | `if` 挑出幾種，其餘 `return true` | 沒有人 | 新狀態自動歸到「可以」 |

`canBook` 是這樣寫的：

```ts
if (s.status === "loading" || s.status === "failed") return false;
return true;
```

加上 `offline` 之後，它的意思變成「離線時可以訂會議室」。沒有錯誤、沒有警告，畫面上的送出鈕亮著。

> **審查時看哪裡**：找處理聯集的 `else`、`default` 和最後一行 `return`。問：「多一種狀態時，它會被歸到這裡，這樣對嗎？」答案是「不一定」的話，改成逐一列出。

這就是把狀態寫成聯集的回報：需求變動時，`tsc` 給你一張待辦清單。清單完不完整，取決於你有沒有用前三種寫法。

## 失敗案例：窄化失效的三種情況

窄化建立在「檢查之後，值沒有變」的假設上。假設不成立時，編譯器有時候會說，有時候不會。下面全部以 7.1 實測，舊文章說的限制有些已經放寬。

### 一、函式晚一點才執行

```ts
let selection = initial;
if (selection === null) return;
setTimeout(() => console.log(selection.room), 0);
```

`setTimeout` 裡的函式晚一點才跑，到時候 `selection` 可能已經換掉了。編譯器會找最後一次賦值的位置：後面沒有再改，窄化就保留（5.4 起）。如果後面多一行 `selection = null`：

```text
ch07/lost.ts(14,32): error TS18047: 'selection' is possibly 'null'.
```

這個錯誤是對的，照順序執行真的會拿到 `null`。

### 二、檢查的是屬性，不是變數

```ts
if (board.selection === null) return "沒有選取";
clear(); // 裡面做了 board.selection = null
return board.selection.room; // 沒有錯誤，執行時會炸
```

```text
property()：Cannot read properties of null (reading 'room')
```

這一次編譯器**沒有**發現。它不會追進 `clear()` 看裡面改了什麼，也不會因為你呼叫了某個函式，就把前面的檢查全部作廢；真的那樣做，幾乎每一行都要重新檢查。這是刻意的取捨，和 Ch 6 的「刻意不健全」同一類。

放進 callback 時，它的態度又相反：

```text
ch07/lost.ts(29,32): error TS18047: 'b.selection' is possibly 'null'.
```

兩種情況的解法相同：**先把值存進 `const`，再檢查、再使用**。`const { selection } = b` 之後，這個名字指向的值不可能再換。

### 三、解構之後失聯

```ts
export function destructured({ status, data }: Load): number {
  return status === "ready" ? data.length : 0; // 記得
}
```

`status` 和 `data` 拆成了兩個變數，編譯器仍然記得它們的關係（4.6 起），前提是用 `const` 解構，或是沒有被重新賦值的參數。換成 `let` 就斷了：

```text
ch07/lost.ts(41,34): error TS18047: 'data' is possibly 'null'.
```

還有一個限制：只有每個成員都有的欄位才能這樣解構。`BoardState` 的 `bookings` 只存在於兩種狀態，`const { status, bookings } = s` 會直接報錯。所以聯集通常先檢查、再解構。

## 把檢查抽成函式

同一個檢查出現第三次，你會想抽出來。抽成函式之後，編譯器還認得嗎？

```ts
const isReal = (b: Booking | undefined) => b !== undefined;
const isMine = (b: Booking | undefined) => b?.owner === "yijun";
```

```text
ch07/guards.ts:6  isReal: (b: Booking | undefined) => b is Booking
ch07/guards.ts:8  isMine: (b: Booking | undefined) => boolean
```

`b is Booking` 叫**型別守衛**（type predicate），意思是「回傳 `true` 時，`b` 是 `Booking`」。5.5 起編譯器會自動推論出來。

第二個沒有推論成守衛，為什麼？守衛的意思是雙向的：`true` 代表是，`false` 代表**不是**。`isMine` 回傳 `false` 時，`b` 可能是別人的預約，仍然是 `Booking`。編譯器不肯替你說這句話，所以篩完的型別沒有變：

```text
ch07/guards.ts:10  real: Booking[]
ch07/guards.ts:12  mine: (Booking | undefined)[]
```

推論也有條件：不能自己標回傳型別。一寫上 `: boolean`，就回到 `(Booking | undefined)[]`。同樣的道理，`filter((n) => !!n)` 用在數字上不會被推論成守衛，因為 `0` 會被一起篩掉。那通常也是個 bug：

```text
[ 3 ] [ 3, 0 ]
```

（同一份 `[3, 0, undefined]`，左邊用 `!!n`，右邊用 `n !== undefined`。實際輸出的那一行，前面還有三個長度。）

### 自己寫守衛，等於簽保證書

```ts
export const isSlot = (v: unknown): v is Slot => typeof v === "object" && v !== null && "start" in v; // 漏了 end
```

```text
結束時間：undefined
```

`Slot` 有 `start` 和 `end`，守衛只檢查了一個，編譯器照樣相信，於是把 `undefined` 當成字串印出來。官方公告的說法是：手寫的守衛和 `as` 一樣不安全。能讓編譯器推論就讓它推論；檢查複雜的外來資料時，別手寫守衛，用 [Ch 10](./10-runtime-validation.md) 的 schema。

### 斷言函式

另一種形式是「不成立就丟錯」：

```ts
export function assertBooking(b: Booking | undefined, id: number): asserts b is Booking {
  if (b === undefined) throw new Error(`找不到預約 ${id}`);
}
```

呼叫之後的每一行，`b` 都算檢查過。適合用在「不該發生，發生了就是程式寫錯」的地方，丟出來的訊息會比 `Cannot read properties of undefined` 有用得多。

## 對比與取捨

描述同一塊畫面，三種寫法：

| | 多個布林 | 一個字串＋選填欄位 | 可辨識聯集 |
|---|---|---|---|
| 範例 | `loading`、`failed`、`data` | `status: "ready"`、`data?: …` | 每種狀態一個成員 |
| 不可能的組合 | 擋不住 | 擋住一半：「完成卻沒有資料」仍然合法 | 寫不出來 |
| 讀資料時 | 到處寫 `data!` 或 `data?.` | 同左 | 檢查 `status` 就好 |
| 新增一種狀態 | 每個處理函式都要想 | 看有沒有窮舉檢查 | `tsc` 列出要改的地方 |
| 適合 | 真的互相獨立的開關 | 過渡時期 | 同一時間只會是其中一種 |

最後一欄不是到處都適用。「側欄開著」和「深色模式」互不影響，四種組合都合法，那就該是兩個布林。硬塞成一個聯集，每加一個開關就要把所有組合列一遍。判斷的問句是：**這兩件事可以同時成立嗎？** 可以，就分開；不可以，就放進同一個聯集。

類似的寫法在別的語言叫和型別（sum type）或帶資料的列舉，Rust 的 `enum`、Swift 的 `enum` 都是。差別在 TypeScript 沒有專用語法，它只是普通物件，所以能直接變成 JSON，也能直接從 API 收到。

## 踩雷集錦

1. **辨識欄位的型別放寬成 `string`**：先寫 `const s = { status: "ready", bookings }` 再傳出去，`status` 會被推論成 `string`，對不上任何成員。解法在 [Ch 6](./06-structural-typing.md) 的推論一節：標註，或 `as const`。
2. **用 `if (count)` 檢查有沒有值**：`0`、`""`、`NaN` 都是假的。「剩 0 間」會被顯示成「不知道」。檢查有沒有值，就寫 `=== undefined` 或 `== null`。
3. **`default` 裡回傳一個「安全的預設值」**：這等於告訴編譯器不用提醒你。新狀態出現時，它會安靜地走進預設值。要留預設值，就先問自己「任何將來的狀態都適用嗎」。
4. **用 `!` 消掉「可能是 null」**：`selection!.room` 是一種斷言，執行期什麼都不做。看到它就問：為什麼編譯器不相信？通常答案是該先存進 `const`，或該用聯集。
5. **以為型別是窮舉的，資料就是窮舉的**：後端先上線了 `"archived"`，前端還不認識。`tsc` 說四種都處理完了，執行期卻走到 `assertNever` 丟錯。來自網路的值要在邊界上檢查，見 [Ch 10](./10-runtime-validation.md)。

## 進階：再往深一層

### 聯集擋得住狀態，擋不住轉換

`BoardState` 保證每一刻都是合法的狀態，但沒有限制**怎麼從一個走到另一個**。從 `loading` 直接跳到 `refreshing`，型別上沒有問題，雖然那代表「還沒有資料就在更新舊資料」。

想連轉換也管，可以把轉換寫成函式，參數只收合法的起點：

```ts
type Ready = Extract<BoardState, { status: "ready" }>;
const refresh = (s: Ready): BoardState => ({ status: "refreshing", bookings: s.bookings });
```

> **語法速讀**：`Extract<聯集, 條件>` 從聯集裡挑出符合條件的成員，內建型別，[Ch 9](./09-conditional-mapped-types.md) 會自己做一個。

沒有先檢查過 `status` 就呼叫 `refresh`，編譯不會過。再進一步就是狀態機，把所有轉換列成一張表。多數畫面用不到那麼完整，[Ch 16](./16-where-state-lives.md) 談 `useReducer` 時會說明什麼時候值得。

### 窄化不是免費的

聯集成員愈多，每個判斷要比對的就愈多。幾十個成員完全沒有感覺；自動產生的型別動輒幾百個成員（例如所有圖示名稱、所有事件），就會拖慢編輯器的反應。7.1 的發布公告裡，有兩項最佳化專門針對聯集的賦值與相等判斷。

所以大型聯集要避免「一個大 `switch` 處理全部」，按領域分成幾個小聯集，對人和對編譯器都比較好。

### 選哪個欄位當辨識欄位

`status`、`type`、`kind` 都常見，專案內統一就好。`shared/domain.ts` 的 `LiveEvent` 用 `type`（`"created"`、`"updated"`、`"deleted"`），但它目前還稱不上可辨識聯集：三種事件的其他欄位完全一樣，檢查 `type` 不會讓你多知道什麼。如果刪除事件只需帶編號，它就該拆成兩個成員。

布林也能當辨識欄位：`{ ok: true; data: T } | { ok: false; error: E }`。這是「結果」型別的常見寫法，[練習 B](./practice-b-typed-api-client.md) 會用到。

## 動手練習

1. **修好 `canBook`**。改寫它，讓新增 `offline` 時 `tsc` 也會點名。改完跑 `node ch07/add-state.ts`，最後一行應該不再列出它。

   <details>
   <summary>參考解答</summary>

   ```ts
   export function canBook(s: BoardState): boolean {
     switch (s.status) {
       case "ready":
       case "refreshing": return true;
       case "loading":
       case "failed": return false;
     }
   }
   ```

   用 `Record<BoardState["status"], boolean>` 的對照表也可以，而且更短。兩者都逼你對每種狀態各做一次決定。

   </details>

2. **預測型別**。在 `narrow.ts` 的 `spare` 裡，把 `if (count)` 換成 `if (count !== undefined)`，`falsy` 的型別會變成什麼？先寫下答案，再跑 `node ch06/lens.ts ch07 narrow`。

   <details>
   <summary>參考解答</summary>

   變成 `undefined`。`0` 走進了第一條路，剩下的只有 `undefined`。同時你會發現最後一行的「沒有了」永遠執行不到，函式要重新想過。做完記得改回來。

   </details>

3. **替排程板的表單設計狀態**。`BookingForm.tsx` 目前只有一個 `message` 字串：`""`、`"訂好了"`、`"E-4090 失敗"`、`"失敗"`。寫一個聯集描述它，要能分辨送出中、欄位錯誤（哪一欄）、時段衝突（和哪一段）、連不上伺服器。

   <details>
   <summary>參考解答</summary>

   ```ts
   type SubmitState =
     | { status: "idle" }
     | { status: "sending" }
     | { status: "done"; booking: Booking }
     | { status: "invalid"; field: string; message: string }
     | { status: "conflict"; with: { start: string; end: string } }
     | { status: "offline" };
   ```

   寫的時候你會冒出產品問題：送出中能不能改欄位？衝突時要不要建議別的時段？這些問題原本就在，聯集逼它們提早出現。實作在 [Ch 21](./21-forms.md)。

   </details>

## 本章重點整理

- 獨立的布林讓狀態數相乘，聯集讓狀態數相加；不能同時成立的事放進同一個聯集。
- 窄化是編譯器順著流程刪去不可能的值，靠的是普通的 JavaScript 判斷。
- `assertNever`、標註回傳型別的 `switch`、`Record` 對照表，都能在新增狀態時點名；`else` 和 `default` 不會。
- 窄化會因為晚執行、改屬性、`let` 解構而失效；先存進 `const` 解決大部分。
- 手寫的型別守衛和 `as` 一樣，是你在作保。

## 自我檢核

- [ ] 不看文字，說出「失敗後重試成功，畫面仍顯示失敗」是怎麼發生的，以及聯集為什麼能避免
- [ ] 看到一段 `if … return false; return true;`，能指出新增狀態時的風險
- [ ] 能解釋 `(b) => b?.owner === "yijun"` 為什麼沒有被推論成守衛
- [ ] 能舉一個編譯器沒發現、執行時卻是 `null` 的例子
- [ ] 想一個你做過的畫面，列出它的狀態，數一數有幾種從來沒有人設計過

## 延伸閱讀

- **[Narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html)** — TypeScript Handbook
  - **讀哪裡**：整篇；「Discriminated unions」到「Exhaustiveness checking」對應本章後半
  - **學到什麼**：所有會觸發窄化的寫法，以及官方版的窮舉檢查
  - **前提知識**：讀完本章，約十五分鐘
- **[Announcing TypeScript 5.5：Inferred Type Predicates](https://devblogs.microsoft.com/typescript/announcing-typescript-5-5/#inferred-type-predicates)** — TypeScript 團隊
  - **讀哪裡**：這一節就好
  - **學到什麼**：編譯器推論守衛的四個條件，以及「成績平均」那個真假值 bug
  - **前提知識**：本章「把檢查抽成函式」
- **[Announcing TypeScript 5.4：Preserved Narrowing in Closures](https://devblogs.microsoft.com/typescript/announcing-typescript-5-4/#preserved-narrowing-in-closures-following-last-assignments)** — TypeScript 團隊
  - **讀哪裡**：這一節
  - **學到什麼**：編譯器怎麼判斷「最後一次賦值」，以及為什麼巢狀函式裡的賦值會讓它放棄
  - **前提知識**：閉包，見 [Ch 4](./04-modern-javascript.md)
- **[Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)** — Alexis King（2019）
  - **讀哪裡**：前半的 `NonEmpty` 例子，Haskell 語法看不懂可以略過
  - **學到什麼**：「讓不合法的狀態無法表示」的思路，用在輸入資料上會是什麼樣子
  - **前提知識**：本章；它也是 Ch 10 的暖身

`draw`、`bookingsOf` 都只認得 `BoardState`。如果使用率報表也需要「載入中、完成、失敗」，難道要再抄一份、把 `Booking[]` 換成別的？下一章讓型別也能收參數。

→ [Ch 8 — 泛型：把型別之間的關係寫下來](./08-generics.md)
