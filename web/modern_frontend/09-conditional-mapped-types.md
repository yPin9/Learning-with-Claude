# Ch 9 — 條件型別與映射型別：用型別計算型別

> **目標**：看得懂 `Partial`、`ReturnType` 這類工具型別的實作，能寫出從路徑字串抽出參數的型別，並判斷什麼時候該停手。

> **環境**：`lab/`、TypeScript 7.1.2。本章的範例只有型別，執行的是檢查它們的 `tsc`；`bash ch09/run.sh` 重跑全部輸出，約三秒。分配式條件型別的規則在 7.1 變嚴，用舊版的讀者結果會不同。

## 為什麼需要這個？

排程板的 API 有這樣一條路徑：

```
PATCH /api/bookings/:id
```

呼叫它的函式要收一個 `id`。最直接的做法是另外寫一個型別 `{ id: string }`。過兩個月路徑改成 `/api/rooms/:room/bookings/:id`，型別沒有人記得改，前端送出的網址裡就留著一個沒被替換的 `:room`。

問題出在同一件事寫了兩次：路徑寫一次，參數的型別又寫一次。前面幾章已經看過類似的重複怎麼消掉：Ch 6 的 `ErrorCode` 從對照表算出來，[Ch 8](./08-generics.md) 的 `BoardEvents` 從 `LiveEvent` 算出來。原則都一樣，**留一份源頭，其餘用算的**。

這一章介紹計算的工具。它們看起來像另一種程式語言，事實上也是：有條件、有迴圈、有遞迴，只是跑在編譯的時候。能力愈大，愈需要知道界線，所以後半會量它的成本。

## 先建立直覺

想像一份試算表。A 欄是你手動輸入的原始資料，其他欄都是公式。

- **映射型別**像把一條公式往下拖：每一列都套用同樣的規則。
- **條件型別**像 `IF`：看這一格符不符合，決定填什麼。
- **`infer`** 像 `MID`、`LEFT` 這類函式：從一格裡切出某一段來用。

```
  A（源頭）            B（公式）
┌──────────┬────────────────────────────┐
│ title     │ =IF(是文字, "可以搜尋", 丟掉) │
│ capacity  │ =IF(是文字, "可以搜尋", 丟掉) │  ← 同一條公式，每列算一次
│ name      │ =IF(是文字, "可以搜尋", 丟掉) │
└──────────┴────────────────────────────┘
```

改 A 欄，B 欄自己跟著變。這是它的價值。壞處你大概也遇過：別人留下的試算表，某一格是三層巢狀的公式，沒有人敢動。

類比失準的地方：試算表算錯會出現 `#REF!`。型別算錯常常得到 `never` 或 `{}`，看起來像正常結果，錯誤要到很遠的地方才浮現。

## 映射型別：走過每一個鍵

`ch09/mapped.ts` 從零做出幾個內建的工具型別：

```ts
type MyPartial<T> = { [K in keyof T]?: T[K] };
type MyRequired<T> = { [K in keyof T]-?: T[K] };
type Mutable<T> = { -readonly [K in keyof T]: T[K] };
type MyPick<T, K extends keyof T> = { [P in K]: T[P] };
type MyRecord<K extends PropertyKey, V> = { [P in K]: V };
```

> **語法速讀**：`[K in keyof T]` 是迴圈：`K` 依序代表 `T` 的每一個鍵。後面的 `T[K]` 是那個鍵原本的型別。`?` 加上「選填」，`-?` 拿掉「選填」，`-readonly` 拿掉「唯讀」。

套用在 `{ title: string; bookedFor?: string; readonly room: string }` 上：

```text
ch09/mapped.ts:12  P1: { title?: string | undefined; bookedFor?: string | undefined; readonly room?: string | undefined; }
ch09/mapped.ts:14  P2: { title: string; bookedFor: string; readonly room: string; }
ch09/mapped.ts:16  P3: { title: string; bookedFor?: string | undefined; room: string; }
```

注意 `P1` 的 `room` 還是 `readonly`，`P3` 的 `bookedFor` 還是選填。寫成 `[K in keyof T]` 時，編譯器知道你在改造 `T`，原本的修飾會保留。這就是為什麼需要減號：不明說拿掉，它就留著。

和內建版本完全相同，由型別測試確認：

```ts
Expect<Equal<MyPartial<Booking>, Partial<Booking>>>,
Expect<Equal<MyRequired<Draft>, Required<Draft>>>,
```

### 用在排程板

表單的錯誤訊息，每個欄位最多一句：

```ts
type FieldErrors<T> = { [K in keyof T]?: string };
```

```text
ch09/mapped.ts(22,38): error TS2561: Object literal may only specify known properties, but 'strat' does not exist in type 'FieldErrors<Booking>'. Did you mean to write 'start'?
```

`Booking` 的欄位改名時，錯誤訊息的型別自動跟上，用到舊名字的地方會被點名。

### 換鍵名，或把鍵丟掉

`as` 可以在迴圈裡改寫鍵：

```ts
type Handlers = { [T in LiveEvent["type"] as `on${Capitalize<T>}`]: (b: Booking) => void };
type KeysOf<T, V> = { [K in keyof T as T[K] extends V ? K : never]: T[K] };
type Numbers = KeysOf<Booking, number>;
```

```text
ch09/mapped.ts:25  Handlers: { onCreated: (b: Booking) => void; onDeleted: (b: Booking) => void; onUpdated: (b: Booking) => void; }
ch09/mapped.ts:28  Numbers: { id: number; version: number; }
```

> **語法速讀**：型別位置上的反引號是**樣板字面值型別**（template literal type），和字串樣板同樣的寫法，算出來的是字串型別。`Capitalize` 是內建的，把第一個字母變大寫。

第二個把鍵改成 `never`，效果是刪掉。空集合裡沒有鍵，這一輪就什麼都不產生。

## 條件型別：型別的 `IF`

```ts
type IsText<T> = T extends string ? "文字" : "其他";
```

`T extends string` 照 [Ch 6](./06-structural-typing.md) 的讀法就是「`T` 是不是 `string` 的子集合」。是，取前面；不是，取後面。

加上 `infer`，可以在比對的同時，替某一塊取名字並拿出來用：

```ts
type ItemOf<T> = T extends readonly (infer Item)[] ? Item : never;
type MyReturnType<F> = F extends (...args: never[]) => infer R ? R : never;
type MyAwaited<T> = T extends Promise<infer V> ? MyAwaited<V> : T;
```

讀法是「如果 `T` 長得像某種東西的陣列，那個『某種東西』叫 `Item`，回傳它」。第三個呼叫了自己：`Promise` 裡面還是 `Promise` 時，一層一層剝到不是為止。

`MyReturnType` 的參數寫 `never[]` 而不是 `any[]`，用的是 Ch 6 的「參數方向相反」：要讓**任何**函式都符合，參數就要填最小的集合。

這幾個也用測試核對：`MyReturnType<typeof fetch>` 和內建的 `ReturnType` 一致，`MyAwaited` 套上去得到 `Response`。內建的 `Awaited` 還處理了更多情況（例如不是 `Promise`、但有 `then` 方法的物件），正式程式用內建的。

## 底層機制：分配律

把聯集交給條件型別，會發生一件不明顯的事：

```ts
type Wrap<T> = T extends unknown ? T[] : never;
type B1 = Wrap<string | number>;
type WrapWhole<T> = [T] extends [unknown] ? T[] : never; // 兩邊包起來就不拆
type B2 = WrapWhole<string | number>;
```

```text
ch09/conditional.ts:13  B1: string[] | number[]
ch09/conditional.ts:16  B2: (string | number)[]
```

`string[] | number[]` 是「整個陣列都是字串，或整個都是數字」；`(string | number)[]` 是「可以混著放」。兩者不同。

規則是：當 `extends` 左邊是**單獨一個型別參數**，而你傳進去的是聯集，編譯器會把聯集拆開，每個成員各算一次，再把結果合起來。這叫**分配律**（distributive conditional types）。

```
Wrap<string | number>
   │ 拆開
   ├── Wrap<string>  → string[]
   └── Wrap<number>  → number[]
   │ 合起來
   ▼
string[] | number[]
```

為什麼這樣設計？因為聯集最常見的用途是篩選，篩選本來就要一個一個看：

```ts
type MyExclude<T, U> = T extends U ? never : T;
```

```text
ch09/conditional.ts:21  C1: "failed" | "ready"
```

`"loading"` 那一次算出 `never`，和其他結果合起來時就消失了。Ch 7 用過的 `Extract` 是同一個公式，兩個分支對調。

（印出來的順序和你寫的不同。聯集是集合，順序沒有意義，7.x 會自己排序。）

不想拆，就用方括號把兩邊各包一層。`[T]` 不再是單獨的型別參數，規則便不適用。

### 分配律的邊界：空集合

拆開空集合，得到零個成員，一次都不算：

```ts
type IsNever<T> = T extends never ? true : false;
type IsNeverOk<T> = [T] extends [never] ? true : false;
```

```text
ch09/conditional.ts:26  D1: never
ch09/conditional.ts:29  D2: true
```

`IsNever<never>` 不是 `true`，也不是 `false`，是 `never`。想判斷「是不是空的」，一定要包方括號。`any` 也很特別，它兩邊都走，得到 `"其他" | "文字"`。

## 進一步：從路徑抽出參數

把遞迴、`infer` 和樣板字面值合在一起，就能解決開頭的問題（`ch09/path.ts`）：

```ts
type ParamNames<P extends string> =
  P extends `${string}:${infer Name}/${infer Rest}` ? Name | ParamNames<Rest>
  : P extends `${string}:${infer Name}` ? Name
  : never;
export type Params<P extends string> = { [N in ParamNames<P>]: string };
```

逐行讀：

1. 路徑長得像「前面任意、一個冒號、名字、斜線、剩下的」嗎？像，就收下名字，對剩下的再做一次。
2. 不像，那是「前面任意、一個冒號、名字」結尾嗎？像，就收下名字。
3. 都不像，沒有參數。

用手走一遍 `/api/rooms/:room/bookings/:id`：

```
"/api/rooms/:room/bookings/:id"   第一行符合：Name = "room"，Rest = "bookings/:id"
"bookings/:id"                    第一行不符（後面沒有斜線）
                                  第二行符合：Name = "id"
結果："room" | "id"
```

```text
ch09/path.ts:10  R1: {}
ch09/path.ts:12  R2: { id: string; }
ch09/path.ts:14  R3: { id: string; room: string; }
```

用在函式簽名上，少給、給錯都擋得住：

```ts
declare function path<const P extends string>(pattern: P, params: Params<P>): string;
```

```text
ch09/path.ts(20,31): error TS2353: Object literal may only specify known properties, and 'ids' does not exist in type 'Params<"/api/bookings/:id">'.
ch09/path.ts(21,41): error TS2741: Property 'id' is missing in type '{ room: string; }' but required in type 'Params<"/api/rooms/:room/bookings/:id">'.
```

路徑改了，所有呼叫的地方立刻變紅。源頭只剩一份。

### 失敗案例：安靜地算錯

再試兩個路徑：

```ts
type R4 = Params<"/api/bookings/:id?date=x">;
const dynamic: string = `/api/bookings/${":id"}`;
type R5 = Params<typeof dynamic>;
```

```text
ch09/path.ts:25  R4: { "id?date=x": string; }
ch09/path.ts:28  R5: {}
```

第一個把查詢字串當成參數名稱的一部分，算出一個荒謬的鍵。至少呼叫時會報錯，你會發現。

第二個比較麻煩。`dynamic` 的型別是 `string`，不是字面值，三行都比對不上，結果是 `{}`，意思變成「這條路徑不需要參數」。`path(dynamic, {})` 沒有任何錯誤，執行時會送出含有 `:id` 的網址。

這就是類比裡說的：型別算不出來時，常常得到一個看起來正常的答案。補法是明確處理這兩種情況：

```ts
type SafeParams<P extends string> = P extends `${infer Path}?${string}` ? Params<Path> : Params<P>;
declare function safePath<const P extends string>(pattern: string extends P ? never : P, params: SafeParams<P>): string;
```

```text
ch09/path.ts:34  R6: { id: string; }
ch09/path.ts(39,12): error TS2345: Argument of type 'string' is not assignable to parameter of type 'never'.
```

`string extends P` 把方向倒過來問：「所有字串都屬於 `P` 嗎？」只有 `P` 就是 `string` 時才成立，於是參數型別變成 `never`，誰都傳不進去。

> **審查時看哪裡**：對每個會計算的型別，問三個輸入：`string`（不是字面值）、`never`、`any`。最後落到哪個分支？那個分支是「報錯」還是「假裝沒事」？

## 7.1 變嚴的地方

分配律有個後果，以前的編譯器沒有認真看待。看這段（`ch09/strict71.ts`），想算出「有哪些狀態可以走到 `To`」：

```ts
type Step<S extends string, To extends S> = `${S} 到 ${To}`;
type Into<S extends string, To extends S> = S extends To ? never : Step<S, To>; // 錯 TS2344
```

```text
ch09/strict71.ts(6,76): error TS2344: Type 'To' does not satisfy the constraint 'S'.
  'To' is only assignable to the non-distributed 'S', but 'S' has been distributed here.
```

`Into` 宣告了 `To extends S`，在分支裡把兩者交給同樣要求 `To extends S` 的 `Step`，看起來理所當然。但 `S` 是聯集，會被拆開。走進分支時，`S` 可能只剩 `"loading"`，而 `To` 是 `"ready"`，`"ready"` 並不屬於 `"loading"`。同一個名字 `S`，在分支裡外代表的集合不一樣大。

依 7.1 的發布公告，7.0 以前不區分這兩個 `S`，這種程式編得過，並算出違反約束的結果（舊版行為為公告所述，本課未實測）。

修法要先問：`Step` 真的需要那個約束嗎？這裡不需要，它只是把兩個字串接起來。

```ts
type StepOk<From extends string, To extends string> = `${From} 到 ${To}`;
type IntoOk<S extends string, To extends S> = S extends To ? never : StepOk<S, To>;
```

```text
ch09/strict71.ts:12  W1: "failed 到 ready" | "loading 到 ready" | "refreshing 到 ready"
ch09/strict71.ts(14,26): error TS2344: Type '"redy"' does not satisfy the constraint 'Status'.
```

「`To` 必須是狀態之一」的檢查留在最外層，拼錯仍然會被抓到。約束真的必要時，另一個選擇是用方括號關掉分配。

### 不是每個分支都會壞

寫這一節時，我以為下面這個也會報錯，結果沒有：

```ts
type PickIfSaved<T, K extends keyof T> = T extends { id: number } ? Pick<T, K> : never;
```

想一下方向就懂了。`T` 被拆小之後，每個成員的鍵**只會變多**：聯集只保留大家都有的鍵，單一成員則還有自己的。所以屬於原本 `keyof T` 的 `K`，一定也屬於拆開後的 `keyof T`。這條推論是成立的，編譯器也就放行。

升級到 7.1 時碰到「has been distributed here」，先判斷它說的是不是真的漏洞。多數時候是，加 `any` 或斷言繞過去會把漏洞留著。

## 成本：型別計算不是免費的

型別越聰明，編譯器和編輯器的工作越多。`tsc --extendedDiagnostics` 會印出**實例化次數**（把型別參數換成具體型別算了幾次）和型別的總數。`ch09/cost.ts` 用兩種實驗來量，數字已經扣掉空檔案的基準。這些是次數，在同一版編譯器上每次都相同。

### 遞迴：有深度上限

把字串拆成一個一個字，兩種寫法：

```ts
type Chars<S extends string> = S extends `${infer H}${infer R}` ? [H, ...Chars<R>] : [];
type Chars<S extends string, Acc extends string[] = []> = S extends `${infer H}${infer R}` ? Chars<R, [...Acc, H]> : Acc;
```

```text
逐字拆開 10 字  實例化 167，新型別 137
逐字拆開 40 字  實例化 527，新型別 1052
逐字拆開 60 字  實例化 634，新型別 1565
    TS5114: Instantiations of type 'Chars' appear infinitely circular.
帶累加器 10 字  實例化 159，新型別 142
帶累加器 40 字  實例化 519，新型別 1057
帶累加器 60 字  實例化 759，新型別 2167
帶累加器 400 字  實例化 4839，新型別 82237
帶累加器 900 字  實例化 10839，新型別 409987
帶累加器 1100 字  實例化 11028，新型別 505536
    TS2589: Type instantiation is excessively deep and possibly infinite.
```

第一種在 60 字就停了，訊息說「看起來無限循環」，其實只是太深。單獨試過邊界：48 字可以，49 字不行。第二種把結果放在參數裡一路帶著走，遞迴呼叫是最後一步，編譯器不必保留每一層（4.5 起的最佳化），可以走到 999 字。

再看第二種的「新型別」：字數從 400 到 900，多了 2.25 倍，型別從八萬變成四十萬，約五倍。每一步都產生一個長一點的陣列型別，加起來和長度的平方成正比。過得了深度限制，不代表划算。

`ParamNames` 是**逐段**遞迴，一條路徑頂多幾個參數，離上限很遠。如果改成逐字處理，一條 50 字的路徑就會壞掉。

### 組合：相乘得很快

樣板字面值遇到聯集，會列出所有組合。替時間寫一個精確的型別，聽起來很誘人：

```text
半小時一格  實例化 0，新型別 171
時:分  實例化 0，新型別 1560
時:分:秒  實例化 0，新型別 87960
時:分-時:分  實例化 0，新型別 95
    TS2590: Expression produces a union type that is too complex to represent.
```

`"00:00"` 到 `"23:30"` 半小時一格，共 48 種，沒有問題。精確到分鐘是 1,440 種，還過得去。加上秒是 86,400 種，為了一個字串格式產生八萬多個型別。起訖時間兩個一組要兩百萬種，編譯器直接拒絕。

實例化次數全部是 0，只看那一欄會以為沒有成本。要看兩個數字。

## 對比與取捨

同一個需求「確保時間格式正確」，三種做法：

| 做法 | 擋得住什麼 | 成本 | 適合 |
|---|---|---|---|
| `string` | 什麼都擋不住 | 無 | 格式由別處保證 |
| 樣板字面值型別 | 程式碼裡寫錯的字面值 | 組合數；而且使用者輸入的仍然是 `string` | 選項少、寫死在程式裡 |
| 品牌型別＋檢查函式（[Ch 6](./06-structural-typing.md)） | 所有來源，包含使用者與網路 | 要寫一個檢查函式 | 來自外部的值 |

型別計算只看得到**編譯時就知道的東西**。路徑、事件名稱、欄位名稱，都寫死在程式裡，很適合；使用者打的字、後端回的資料，型別算得再精細也擋不到。

另一個替代方案是產生程式碼：從 API 規格檔產出一份普通的型別檔。它多一個建置步驟，但結果攤開在眼前，讀得懂也搜尋得到。端點有幾百個時，通常比一套精巧的型別好維護。

### 可讀性的界線

- 內建的（`Pick`、`Omit`、`Awaited`…）夠用就用內建的。
- 自己寫的，超過一層條件加一層遞迴，就附上型別測試，並在旁邊寫一個輸入與輸出的例子。
- 只有一個地方用到，直接把結果寫出來。
- 團隊裡只有一個人看得懂，它就是風險。那個人休假時，錯誤訊息會落在別人身上。

## 踩雷集錦

1. **忘了分配律**：`T extends string ? …` 遇到聯集會拆開算，`boolean` 也會（它是 `true | false`）。結果多出一個意外的聯集時，先試試包方括號。
2. **用 `T extends never` 檢查空集合**：永遠得到 `never`。要寫 `[T] extends [never]`。
3. **忘了非字面值的 `string`**：從字串抽資訊的型別，遇到普通 `string` 會落到最後一個分支。確認那個分支會報錯，不是回傳 `{}`。
4. **以為 `Omit` 會檢查鍵名**：內建的 `Omit<Booking, "titel">` 拼錯也不會報錯，因為它的第二個參數沒有要求是 `keyof T`；`Pick` 就會。需要的話自己包一層：`type StrictOmit<T, K extends keyof T> = Omit<T, K>`。
5. **在工具型別裡用 `any` 換取編譯通過**：下游會全部變成 `any`，而且沒有任何跡象。型別測試用 `Equal` 可以抓到，只測「能不能指派」抓不到。

## 進階：再往深一層

### `Equal` 為什麼寫成那樣

```ts
export type Equal<A, B> = (<T>() => T extends A ? 1 : 2) extends (<T>() => T extends B ? 1 : 2) ? true : false;
```

直覺的寫法是「`A extends B` 而且 `B extends A`」。它有漏洞：`any` 和誰互相指派都成立，於是 `Equal<any, Booking>` 會是 `true`，剛好漏掉最想抓的情況。

上面的寫法換了問法。它做出兩個**還沒算完**的條件型別，讓編譯器比較它們是不是同一條公式。`T` 是未知的，編譯器無法先算出答案，只能要求 `A` 和 `B` 完全相同。這靠的是編譯器的實作方式，不是語言規格的承諾；社群廣泛使用，但升級大版本時，型別測試本身也值得先跑一次「該錯的有沒有錯」。本課每個測試檔都故意留一條錯的，就是為了這件事。

### 找出拖慢編譯的型別

編輯器變得遲鈍時，先看 `--extendedDiagnostics` 的整體數字，再用 `--generateTrace 目錄` 產生紀錄，看時間花在哪些檔案。官方的效能頁面列了幾個常見原因，其中一條是：把複雜的條件型別取個名字、獨立成別名，編譯器才能重複使用算過的結果；直接寫在函式簽名裡，每次呼叫都重算。

### 反過來，用型別擋住錯誤的用法

`safePath` 的手法可以推廣：把參數型別算成 `never`，等於「在這種情況下禁止呼叫」。缺點是錯誤訊息只說「不能指派給 `never`」，看的人不知道為什麼。有些套件會改成算出一段字串，例如 `"路徑必須是字面值"`，讓說明出現在錯誤訊息裡。寫給別人用的型別，值得多做這一步。

## 動手練習

1. **挑出可以是 `null` 的欄位**。寫 `NullableKeys<T>`，讓 `NullableKeys<Booking>` 得到 `"bookedFor"`。

   <details>
   <summary>參考解答</summary>

   ```ts
   type NullableKeys<T> = keyof { [K in keyof T as null extends T[K] ? K : never]: T[K] };
   ```

   方向是 `null extends T[K]`：「`null` 是不是這個欄位允許的值」。寫成 `T[K] extends null` 問的是「這個欄位是不是只能是 `null`」，`string | null` 不符合。

   </details>

2. **拆開方法與路徑**。寫 `Split<"PATCH /api/bookings/:id">`，得到 `{ method: "PATCH"; path: "/api/bookings/:id" }`。格式不對時要得到 `never`。

   <details>
   <summary>參考解答</summary>

   ```ts
   type Method = "GET" | "POST" | "PATCH" | "DELETE";
   type Split<R extends string> = R extends `${infer M extends Method} ${infer P}` ? { method: M; path: P } : never;
   ```

   `infer M extends Method` 在取出的同時加上約束，不是四種方法之一就算比對失敗。[練習 B](./practice-b-typed-api-client.md) 會從這裡開始。

   </details>

3. **預測成本**。座位編號的型別 `` `${Letter}${Num}` `` 有 26 個英文字母乘上 50 個號碼。它算不算太大？改成「兩個座位一組」呢？先估算，再照 `cost.ts` 的寫法加一行量量看。

   <details>
   <summary>參考解答</summary>

   單一座位 1,300 種，和「時:分」同一個量級，可以接受。兩個一組是 169 萬種，和「時:分-時:分」一樣會得到 TS2590。估算方法就是把每個插值的種類數相乘。

   </details>

## 本章重點整理

- 映射型別走過每個鍵，條件型別做選擇，`infer` 取出一塊；目的都是只留一份源頭。
- 單獨的型別參數遇到聯集會拆開計算；用方括號包起來可以關掉。
- 7.1 起，拆開後的 `T` 不再等同原本的 `T`，依賴舊假設的約束會報錯。
- 型別算不出來時常常得到 `{}` 或 `never`，要主動檢查非字面值的 `string`。
- 遞迴有深度上限，組合會相乘；用 `--extendedDiagnostics` 看次數，不要憑感覺。

## 自我檢核

- [ ] 不看範例，寫出 `Partial` 和 `Exclude` 的實作
- [ ] 能向同事解釋 `string[] | number[]` 和 `(string | number)[]` 的差別，以及分配律怎麼造成它
- [ ] 能用手推導 `Params<"/a/:x/b/:y">` 的每一步
- [ ] 看到「has been distributed here」，說得出它在抱怨什麼
- [ ] 能替團隊訂一條規則：什麼樣的型別要附測試，什麼樣的該改成直接寫出來

## 延伸閱讀

- **[Conditional Types](https://www.typescriptlang.org/docs/handbook/2/conditional-types.html)** — TypeScript Handbook
  - **讀哪裡**：整篇，約十五分鐘；最後的「Distributive Conditional Types」對應本章的分配律
  - **學到什麼**：官方的推導過程，以及 `infer` 用在函式上的範例
  - **前提知識**：讀完本章
- **[Announcing TypeScript 7.1](https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/)** — TypeScript 團隊（2026-12-17）
  - **讀哪裡**：「Stronger Checks When Using Distributive Type Parameters」
  - **學到什麼**：這項改變的完整理由，以及用「貓與動物」說明的版本
  - **前提知識**：本章「7.1 變嚴的地方」
- **[TypeScript 4.5：Tail-Recursion Elimination on Conditional Types](https://www.typescriptlang.org/docs/handbook/release-notes/typescript-4-5.html)** — TypeScript 發布紀錄
  - **讀哪裡**：這一小節
  - **學到什麼**：怎麼把遞迴改寫成帶累加器的形式，以及為什麼有些寫法享受不到
  - **前提知識**：本章「遞迴：有深度上限」
- **[Performance](https://github.com/microsoft/TypeScript/wiki/Performance)** — TypeScript 團隊
  - **讀哪裡**：先讀「Writing Easy-to-Compile Code」，其餘等遇到問題再查
  - **學到什麼**：哪些型別寫法比較省，以及怎麼向官方回報效能問題
  - **前提知識**：寫過一個中型的 TypeScript 專案會比較有感

四章下來，型別能描述的東西已經很多：形狀、狀態、關係、計算。但它們有一個共同的前提，就是資料真的長那樣。`JSON.parse` 和 `fetch` 不理會你的型別，下一章在它們進門的地方設一道檢查。

→ [Ch 10 — 執行期邊界：型別擋不住網路送來的東西](./10-runtime-validation.md)
