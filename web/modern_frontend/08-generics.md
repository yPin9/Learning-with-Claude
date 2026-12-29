# Ch 8 — 泛型：把型別之間的關係寫下來

> **目標**：能替自己的函式與元件寫出推論得準的泛型簽名，看得出哪些泛型是多餘的，並知道「只出現在回傳值的 `T`」為什麼危險。

> **環境**：`lab/`、TypeScript 7.1.2、Node 26.11、React 19.3.1 的型別。重跑全部輸出：`bash ch08/run.sh`，約一秒。

## 為什麼需要這個？

[Ch 7](./07-narrowing.md) 做出了 `BoardState`：讀取中、完成、更新中、失敗，除了讀取中，每一種都帶著自己的資料。現在使用率報表也要抓資料，也會讀取中、也會失敗，差別只在成功時拿到的是一個數字，不是預約清單。

有三條路：

1. 抄一份，把 `Booking[]` 改成 `number`。第三個畫面再抄一份。`assertNever`、`dataOr` 這些配套也跟著抄。
2. 把資料欄位的型別寫成 `any`。只要寫一份，但從此讀出來的東西沒有保護。
3. 寫一份，把「資料是什麼型別」空下來，用的時候再填。

第三條就是泛型。很多語言有它，語法也像。TypeScript 的特別之處在於**推論**：多數時候你不用填，編譯器會從你傳進去的東西倒推。所以這一章花在語法的篇幅很少，大半在談「怎麼寫，它才推得準」。

## 先建立直覺

想像車站的行李寄放處。

- **收 `any` 的寄放處**：什麼都收，領回時給你「一個東西」。你說它是吉他就是吉他，錯了自己負責。
- **收 `unknown` 的寄放處**：什麼都收，領回時給你一個封住的箱子，拆開檢查過才能用。
- **泛型的寄放處**：收下時發一張號碼牌，上面寫著「吉他」。櫃台不需要懂樂器，只保證**領回的和寄放的是同一種**。

```
寄放            號碼牌 T              領回
Booking[] ──▶  T = Booking[]  ──▶  Booking[]
0.62      ──▶  T = number     ──▶  number
```

號碼牌的價值在於把「進」和「出」綁在一起。如果只有領回時才看牌子、寄放時沒有人寫，那張牌就沒有意義。這句話後面會變成一條判斷準則。

類比失準的地方：真的號碼牌執行時存在，型別參數不存在。程式跑起來之後，沒有任何地方查得到 `T` 是什麼。

## 三種寫法收同樣的東西

`ch08/load.ts` 把同一個「取第一個」寫三遍：

```ts
const firstAny = (list: any[]): any => list[0];
const firstUnknown = (list: unknown[]): unknown => list[0];
const first = <T>(list: T[]): T | undefined => list[0];
```

> **語法速讀**：`<T>` 宣告一個型別參數，讀作「對任何型別 T」。`(list: T[]): T | undefined` 是「收一個 T 的陣列，回傳 T 或 `undefined`」。`T` 只是名字，習慣用大寫開頭。

三個都傳會議室陣列進去：

```text
ch08/load.ts:28  a: any
ch08/load.ts:30  b: unknown
ch08/load.ts:32  c: Room | undefined
```

接著讀欄位，還故意拼錯：

```text
ch08/load.ts(35,3): error TS18046: 'b' is of type 'unknown'.
ch08/load.ts(36,6): error TS2551: Property 'capcity' does not exist on type 'Room'. Did you mean 'capacity'?
```

`a.capcity.toFixed()` 在第 34 行，沒有出現在清單裡。`any` 把「不知道」說成「都可以」。

### 把 `BoardState` 變成 `Load<T>`

```ts
export type Load<T, E = { code: string }> =
  | { status: "loading" }
  | { status: "ready"; data: T }
  | { status: "refreshing"; data: T }
  | { status: "failed"; error: E };

export function dataOr<T>(s: Load<T>, fallback: T): T {
  return s.status === "ready" || s.status === "refreshing" ? s.data : fallback;
}
```

型別也能有參數，`Load<Booking[]>` 相當於 Ch 7 的 `BoardState`（欄位名改成通用的 `data` 與 `error`），`Load<number>` 給報表用。`E = { code: string }` 是**預設值**：大多數畫面的錯誤都是一個代碼，不必每次都寫。

配套的 `dataOr` 只寫一次，兩邊都能用，拿到的型別各自正確：

```text
ch08/load.ts:15  bookings: Booking[]
ch08/load.ts:17  usage: number
```

## 底層機制：推論怎麼進行

你沒有寫過 `first<Room>(rooms)`，`T` 是編譯器解出來的。流程大致是：

```
呼叫 first(rooms)
   │
   ├─ 1. 收集線索：參數要 T[]，你給了 Room[]  →  T 可能是 Room
   ├─ 2. 選定：把所有線索合成一個答案          →  T = Room
   ├─ 3. 檢查約束與每個參數                    →  通過
   └─ 4. 代回回傳型別                          →  Room | undefined
```

看起來理所當然，但第一、二步有三個地方會影響你怎麼寫。

### 每個出現 `T` 的參數都是線索

```ts
function pair<T>(a: T, b: T): T[] { return [a, b]; }
pair("tokyo", 12); // 錯 TS2345
```

```text
ch08/infer.ts(3,15): error TS2345: Argument of type 'number' is not assignable to parameter of type 'string'.
```

兩條線索，一條說 `string`，一條說 `number`。編譯器不會自動合成 `string | number`，它選第一個，再抱怨第二個不符。這是刻意的：兩個參數共用一個 `T`，通常代表你想要它們一樣。真的要混合，就明說 `pair<string | number>(…)`。

### 約束會改變推論的精細度

```ts
const loose = <T>(v: T[]): T[] => v;
const tight = <T extends string>(v: T[]): T[] => v;
const exact = <const T extends readonly unknown[]>(v: T): T => v;
```

三個都收 `["list", "grid"]` 這類陣列：

```text
ch08/infer.ts:13  l: string[]
ch08/infer.ts:15  t: ("grid" | "list")[]
ch08/infer.ts:17  e: readonly ["list", "grid", { readonly cols: 24; }]
```

> **語法速讀**：`T extends string` 是**約束**（constraint）：`T` 必須是 `string` 的子集合。型別位置的 `extends` 和 class 繼承無關，照 Ch 6 的說法就是「可指派給」。

第一個沿用 [Ch 6](./06-structural-typing.md) 的放寬規則，得到 `string[]`。第二個因為約束提到了字串，編譯器認為你在乎是哪些字串，字面值就留著。第三個的 `const` 等於替呼叫的人加上 `as const`，連巢狀物件和順序都保留。

所以約束有兩個用途：限制誰能傳，以及告訴編譯器「請記細一點」。設計要被別人呼叫的函式時，第二個用途常常更重要。

### 有些參數不該當線索

檢視模式可以是 `list` 或 `grid`，第二個參數是找不到時的預設：

```ts
const chooseLoose = <T extends string>(options: T[], fallback: T): T => options[0] ?? fallback;
const wrong = chooseLoose(["list", "grid"], "gird"); // 拼錯，但 T 被撐大了
```

```text
ch08/infer.ts:23  wrong: "gird" | "grid" | "list"
```

拼錯的 `"gird"` 也被當成線索，`T` 變成三種字串的聯集，於是一切都合法。你的意思是「選項由第一個參數決定，第二個要從裡面挑」。用內建的 `NoInfer` 把後者排除在線索之外（5.4 起）：

```ts
const choose = <T extends string>(options: T[], fallback: NoInfer<T>): T => options[0] ?? fallback;
```

```text
ch08/infer.ts(25,26): error TS2345: Argument of type '"gird"' is not assignable to parameter of type '"grid" | "list"'.
```

> **審查時看哪裡**：同一個 `T` 出現在兩個以上的參數時，問「哪一個說了算？」如果有主從之分，從屬的那個就該包 `NoInfer`。

## `keyof` 與索引存取：物件和欄位名稱的關係

泛型真正好用的地方，是描述「這個參數是**那個參數的**某個欄位」：

```ts
export function get<T, K extends keyof T>(obj: T, key: K): T[K] {
  return obj[key];
}
```

`keyof T` 是 `T` 的所有鍵，`K extends keyof T` 要求 `K` 是其中之一，`T[K]` 是「`T` 的 `K` 欄位的型別」，叫**索引存取型別**。三個零件合起來，回傳型別就跟著你給的欄位名稱走：

```text
ch08/pick.ts:10  v: number
ch08/pick.ts:12  who: string | null
ch08/pick.ts(14,8): error TS2345: Argument of type '"titel"' is not assignable to parameter of type 'keyof Booking'.
```

`get(b, "version")` 是 `number`，`get(b, "bookedFor")` 是 `string | null`，拼錯的 `"titel"` 被擋下。

如果少了 `K`，寫成 `get<T>(obj: T, key: keyof T): T[keyof T]`，回傳型別會變成所有欄位型別的聯集 `string | number | null`。`K` 的作用是記住「你這次給的是**哪一個**鍵」。

### 實作裡的 `as`

```ts
export function pick<T extends object, K extends keyof T>(obj: T, keys: readonly K[]): Pick<T, K> {
  return Object.fromEntries(keys.map((k) => [k, obj[k]])) as Pick<T, K>; // 安全：鍵全部來自 keys，值全部來自 obj
}
```

`Object.fromEntries` 的回傳型別很粗略，編譯器跟不上這種逐一搬移的邏輯，所以這裡有一個 `as`。泛型工具函式常見這種結構：**外面的簽名精確，裡面有一個經過說明的斷言**。`as` 集中在一個小函式裡，附上理由，再用測試補強；比起散落在五十個呼叫的地方，好審查得多。

它仍然有一個誠實的缺口。傳進去的 `keys` 如果是執行期才決定的 `(keyof Booking)[]`，型別會說「九個欄位全都有」，實際上可能只有兩個。欄位清單寫死在程式裡時，簽名才準確。

### 測試你的型別

簽名寫錯時，呼叫的地方可能照樣編得過，只是型別變成 `any` 或太寬。所以型別也要測。`ch08/equal.ts` 有兩個小工具，用起來像這樣：

```ts
type D = Expect<Equal<typeof draft, Pick<Booking, "room" | "title" | "start">>>;
type T2 = Expect<Equal<typeof usage, string>>; // 錯 TS2344
```

```text
ch08/load.ts(20,18): error TS2344: Type 'false' does not satisfy the constraint 'true'.
```

兩個型別完全相同，`Equal` 是 `true`；不同就是 `false`，而 `Expect<T extends true>` 用約束把它變成編譯錯誤。第二行故意寫錯，確認這個工具真的會叫。`Equal` 裡面用到條件型別，[Ch 9](./09-conditional-mapped-types.md) 會拆開。實務專案可以用 Vitest 的 `expectTypeOf`，它還能單獨比對函式的參數或回傳值。

## 進一步：型別安全的事件匯流排

排程板有好幾種事件：後端推來的新增、修改、刪除，加上使用者點選格子。負責轉送事件的小模組叫事件匯流排。沒有型別時，事件名稱是任意字串、內容是任意東西，拼錯名稱的結果是「永遠收不到」，不會有錯誤。

先用一個型別寫下「名稱對應到什麼內容」：

```ts
type BoardEvents = Record<LiveEvent["type"], Booking> & { selected: { room: string; start: string } };
```

`LiveEvent["type"]` 又是索引存取，取出 `"created" | "updated" | "deleted"`。後端多一種事件時，這裡自動跟著多。

再讓匯流排收這張表當參數：

```ts
export type Bus<E extends object> = {
  on: <K extends keyof E>(type: K, handler: (payload: E[K]) => void) => () => void;
  emit: <K extends keyof E>(type: K, payload: E[K]) => void;
};
```

結構和 `get` 一樣：`K` 記住名稱，`E[K]` 找出內容。注意有兩層參數。`E` 在建立匯流排時決定，`K` 在每次呼叫 `on` 或 `emit` 時決定。`on` 回傳一個取消訂閱的函式。

```text
「專案週報」取消了
選了 seoul 09:00
選了 tokyo 15:00
```

用錯時：

```text
ch08/bus.ts(35,21): error TS2740: Type '{ room: string; start: string; }' is missing the following properties from type 'Booking': id, title, date, end, and 3 more.
ch08/bus.ts(36,8): error TS2345: Argument of type '"delete"' is not assignable to parameter of type '"created" | "deleted" | "selected" | "updated"'.
ch08/bus.ts(37,29): error TS2339: Property 'title' does not exist on type '{ room: string; start: string; }'.
```

第三個最有意思：`bus.on("selected", (s) => s.title)` 裡沒有標註 `s` 的型別，是 `"selected"` 這個字串決定了它。

### 沒擋住的那一個

輸出的第三行「選了 tokyo 15:00」，來自這一行：

```ts
bus.emit("selected", booking); // 沒有錯誤：Booking 也有 room 和 start，形狀符合（Ch 6）
```

寫這一章時，我原本把它列在「應該報錯」的清單裡，結果 `tsc` 放行。把整筆預約當成「選取的格子」送出去，意思不對，形狀卻符合。泛型保證的是**名稱和形狀的對應**，語意相近的兩種內容，它分不出來。要擋，就得讓形狀不同，例如在 `selected` 的內容裡加一個其他事件沒有的欄位。

## 泛型元件

元件是函式，所以也能有型別參數。`ch08/Select.tsx` 是一個可以裝任何選項的下拉選單：

```tsx
type SelectProps<T> = {
  items: readonly T[];
  value: T | null;
  onChange: (item: T) => void;
  keyOf: (item: T) => string;
  labelOf: (item: T) => string;
};

export function Select<T>({ items, value, onChange, keyOf, labelOf }: SelectProps<T>) { … }
```

使用時不必寫 `<Select<Room> …>`，`T` 從 `items` 推論：

```tsx
<Select items={rooms} value={room} onChange={setRoom} keyOf={(r) => r.id} labelOf={(r) => `${r.name}（${r.capacity} 人）`} />
<Select items={[30, 60, 90]} value={60} onChange={(n) => n.toFixed(0)} keyOf={String} labelOf={(n) => `${n} 分鐘`} />
```

同一個元件，第一個選到的是 `Room`，第二個是 `number`。寫錯欄位會被指出來：

```text
ch08/Select.tsx(30,87): error TS2339: Property 'code' does not exist on type 'Room'.
```

和原生的 `<select>` 比較：它只認得字串，選完後你得自己用 `id` 找回那間會議室。[Ch 21](./21-forms.md) 和 [練習 D](./practice-d-room-picker.md) 會再用到這個形狀。

一個語法上的坑：在 `.tsx` 檔裡，箭頭函式寫 `<T>(x: T) => x` 會被當成 JSX 標籤，錯誤訊息是「JSX element 'T' has no corresponding closing tag」。改寫成 `<T,>(x: T) => x`，或用 `function` 宣告。

## 失敗案例：偽裝成泛型的 `as`

```ts
const parse = <T>(text: string): T => JSON.parse(text) as T;
const rooms = parse<Room[]>('{"code":"E-5000"}');
rooms.map((r) => r.name);
```

```text
ch08/limits.ts:24  rooms: Room[]
rooms.map is not a function
```

型別說是會議室陣列，執行時是一個錯誤物件。

回到號碼牌的比喻：寄放時沒有人寫牌子，領回時你自己填。`T` 在簽名裡只出現在回傳值，**沒有任何輸入能決定它**，所以它完全由呼叫的人宣稱，作用等於把 `as Room[]` 藏進函式裡。更糟的是，搜尋 ` as ` 找不到呼叫的地方，尖括號看起來又很專業。

排程板的 `app/src/api.ts` 正是如此：

```ts
async function request<T>(path: string, init: RequestInit = {}): Promise<T> { … return body as T; }
export const getRooms = (signal?: AbortSignal) => request<Room[]>("/api/rooms", { signal: signal ?? null });
```

這是 FE-05 的根源。有些常用套件也提供這種簽名，因為方便。它不是絕對不能用，但要知道自己在簽保證書。[Ch 10](./10-runtime-validation.md) 會讓 `T` 有真正的來源：傳入一份描述形狀的 schema，`T` 由它推論出來，執行時也用它檢查。

## 對比與取捨

什麼時候該寫泛型：

| 情況 | 用什麼 | 理由 |
|---|---|---|
| 輸出的型別取決於輸入 | 泛型 | 有關係要記錄 |
| 兩個參數的型別要互相配合 | 泛型 | 同上 |
| 只要求參數有某些欄位，回傳固定型別 | 普通參數 `(x: { name: string })` | 結構化型別已經夠了 |
| 只有兩三種已知的型別 | 聯集 | 列得完就列出來，讀的人比較輕鬆 |
| 還不知道是什麼，要先檢查 | `unknown` | 泛型不會幫你檢查 |

官方手冊給了一條好記的準則：**型別參數應該至少出現兩次**。只出現一次，就沒有把任何東西連起來。

```ts
export const label1 = <T extends { name: string }>(x: T): string => x.name;
export const label2 = (x: { name: string }): string => x.name; // 一模一樣，少一個符號
```

計算次數時，推論出來的回傳型別也算；只寫在函式內部的不算。

和別的語言比：Java 的泛型也在編譯後抹除，Go 的泛型用約束列出可接受的型別集合，C++ 的樣板則是每種型別各產生一份程式碼。TypeScript 屬於抹除的一派，所以在函式裡寫 `if (T === string)` 是不可能的，要分辨就得多傳一個執行期看得到的值。

## 踩雷集錦

1. **以為約束等於型別本身**：`<T extends { name: string }>(x: T): T` 裡回傳 `{ name }` 會報 TS2322，訊息是「'T' could be instantiated with a different subtype」。`T` 由呼叫的人決定，可能還有 `capacity`；你還的東西少了欄位。要回傳就 `{ ...x, name }`，或乾脆不要用泛型。
2. **`useState([])` 推論出 `never[]`**：沒有線索時，空陣列的型別是 `never[]`，之後放什麼都報錯：`Type 'number' is not assignable to type 'never'`。寫成 `useState<Booking[]>([])`。`new Set()` 則是 `Set<unknown>`，放得進去，拿出來不能用。
3. **型別參數只給一半**：`pick<Booking>(b, ["id"])` 會報「Expected 2 type arguments, but got 1」。要嘛全部推論，要嘛全部寫出來。設計 API 時若一定要指定一個、推論另一個，把函式拆成兩段呼叫，像 `createBus<Events>()` 之後再 `.on(…)`。
4. **型別參數取名 `T`、`U`、`V`、`W`**：超過兩個就沒有人記得誰是誰。`Item`、`Key`、`Events` 讀起來快得多。
5. **把一次性的程式泛型化**：只有一個呼叫者的函式，寫具體型別就好。等第二個用途真的出現，再把不同的部分抽成參數，抽錯的機率低很多。

## 進階：再往深一層

### 泛型也會說謊

```ts
const literal = renameOk({ name: "Tokyo", capacity: 12 } as const, "Osaka");
```

```text
ch08/limits.ts:11  literal: { readonly name: "Tokyo"; readonly capacity: 12; }
型別說是 Tokyo，實際是 Osaka
```

`renameOk` 收 `T`、還 `{ ...x, name }`，通過了檢查。但當 `T` 的 `name` 是字面值 `"Tokyo"` 時，換掉名字之後就不再是 `T` 了。嚴格的回傳型別應該是 `Omit<T, "name"> & { name: string }`。日常程式很少會踩到，寫公用函式時要想一下：「我改過的欄位，型別還對嗎？」

### 型別參數放低一點

官方手冊還有一條準則：能用參數本身，就不要用約束。比較：

```ts
const first1 = <T>(list: T[]) => list[0];
const first2 = <L extends any[]>(list: L) => list[0];
```

第一個回傳元素型別，第二個回傳 `any`，因為編譯器在函式裡只能用約束 `any[]` 來計算 `list[0]`。把參數放在「真正會變的最小單位」上，推論就會比較準。

### 內建的 `Object.groupBy`

`pick.ts` 自己寫了 `groupBy`，用來示範「鍵的型別由 callback 的回傳值推論」：

```text
ch08/pick.ts:28  byPart: { 上午?: Booking[] | undefined; 下午?: Booking[] | undefined; }
```

JavaScript 已經內建 `Object.groupBy`，型別也是同樣的設計。每個鍵都是選填的，因為沒有人能保證上午真的有會議。實際專案用內建的就好。

## 動手練習

1. **寫 `countBy`**。在 `lab/my-types/count.ts` 寫一個函式，收陣列與取鍵的函式，回傳每個鍵出現幾次。要求 `countBy(bookings, (b) => (b.start < "12:00" ? "上午" : "下午"))` 的結果，打 `.` 時只會提示兩個鍵。

   <details>
   <summary>參考解答</summary>

   ```ts
   export const countBy = <T, K extends string>(xs: readonly T[], keyOf: (x: T) => K): Partial<Record<K, number>> => {
     const out: Partial<Record<K, number>> = {};
     for (const x of xs) {
       const k = keyOf(x);
       out[k] = (out[k] ?? 0) + 1;
     }
     return out;
   };
   ```

   `K extends string` 讓字面值留下來。把約束拿掉試試：鍵不是字串或數字時，`Record<K, …>` 會先抗議。

   </details>

2. **替匯流排加上 `once`**。只收一次事件就自動取消訂閱。寫成獨立的函式，不要改 `bus.ts`。

   <details>
   <summary>參考解答</summary>

   ```ts
   export function once<E extends object, K extends keyof E>(bus: Bus<E>, type: K, handler: (payload: E[K]) => void): void {
     const off = bus.on(type, (payload) => { off(); handler(payload); });
   }
   ```

   `E` 從 `bus` 推論，`K` 從 `type` 推論，`handler` 的參數就跟著確定。先 `off()` 再呼叫 `handler`，這樣 `handler` 裡再次送出同一個事件時不會無限循環。

   </details>

3. **找多餘的泛型**。以下三個簽名，哪些該改成不用泛型？

   ```ts
   declare function log<T>(x: T): void;
   declare function wrap<T>(x: T): { value: T };
   declare function load<T>(url: string): Promise<T>;
   ```

   <details>
   <summary>參考解答</summary>

   `log` 的 `T` 只出現一次，改成 `(x: unknown): void`。`wrap` 出現兩次，把輸入和輸出連起來，保留。`load` 的 `T` 只出現在回傳值，是偽裝的 `as`；誠實的寫法是回傳 `Promise<unknown>`，或多收一個 schema 參數。

   </details>

## 本章重點整理

- 泛型記錄的是關係：輸出和輸入、參數和參數之間。沒有關係，就不需要它。
- `T` 由編譯器從線索解出來；約束能讓字面值留下，`NoInfer` 能排除不該當線索的參數。
- `K extends keyof T` 加上 `T[K]`，可以表達「這個物件的這個欄位」。
- 只出現在回傳值的 `T`，等於藏起來的 `as`。
- 泛型保證形狀的對應，不保證語意，也不在執行期留下任何東西。

## 自我檢核

- [ ] 用「寄放與領回」向同事解釋 `any`、`unknown`、泛型的差別
- [ ] 看到 `request<Room[]>("/api/rooms")`，能說出這行保證了什麼、沒有保證什麼
- [ ] 能解釋為什麼 `<T extends string>` 和 `<T>` 推論出來的結果不同
- [ ] 不看範例，寫出 `get(obj, key)` 的簽名
- [ ] 找一個你寫過或看過的泛型函式，數一數每個型別參數出現幾次

## 延伸閱讀

- **[Generics](https://www.typescriptlang.org/docs/handbook/2/generics.html)** — TypeScript Handbook
  - **讀哪裡**：從「Generic Constraints」讀到「Generic Parameter Defaults」；談 class 的部分可以略過
  - **學到什麼**：官方對約束與預設值規則的完整說明
  - **前提知識**：讀完本章
- **[More on Functions：Guidelines for Writing Good Generic Functions](https://www.typescriptlang.org/docs/handbook/2/functions.html#guidelines-for-writing-good-generic-functions)** — TypeScript Handbook
  - **讀哪裡**：這一節的三條準則
  - **學到什麼**：「型別參數應該出現兩次」的出處，以及另外兩條的對照範例
  - **前提知識**：讀完本章
- **[Announcing TypeScript 5.4：The NoInfer Utility Type](https://devblogs.microsoft.com/typescript/announcing-typescript-5-4/#the-noinfer-utility-type)** — TypeScript 團隊
  - **讀哪裡**：這一節
  - **學到什麼**：沒有 `NoInfer` 之前大家怎麼繞，以及為什麼那個繞法有點彆扭
  - **前提知識**：本章「有些參數不該當線索」
- **[Testing Types](https://vitest.dev/guide/testing-types)** — Vitest 文件
  - **讀哪裡**：整篇，十分鐘；「Reading Errors」教你看懂它的錯誤訊息
  - **學到什麼**：怎麼把型別測試放進平常的測試流程
  - **前提知識**：用過任何測試框架；Ch 36 之前先知道有這件事就好

`LiveEvent["type"]`、`Pick`、`Partial`、`Extract`、`Equal`，這一章用了好幾個「從型別算出型別」的東西，都還沒有解釋。下一章自己把它們做出來，也看看算過頭時要付什麼代價。

→ [Ch 9 — 條件型別與映射型別：用型別計算型別](./09-conditional-mapped-types.md)
