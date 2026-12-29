# Ch 6 — 結構化型別與推論：TypeScript 比對的是形狀

> **目標**：能預測一個值可不可以放進某個型別，看懂 `tsc` 的長錯誤訊息，並說得出 TypeScript 在哪些地方刻意不保證安全。

> **環境**：`lab/`（[Ch 0](./00-environment-setup.md) 裝好的）、TypeScript 7.1.2、Node 26.11。設定是 `strict` 加上 `noUncheckedIndexedAccess`。重跑全部輸出：`bash ch06/run.sh`，約一秒。

## 為什麼需要這個？

排程板的後端回傳一筆會議室：

```json
{ "id": "tokyo", "name": "Tokyo", "capacity": 12, "equipment": ["投影機"] }
```

這個物件從哪裡來？網路上的一串文字，經過 `JSON.parse` 變成物件。沒有人呼叫過 `new Room()`，它身上也沒有任何標記說自己是 `Room`。

如果你從 Java 或 C# 過來，會覺得少了一步。那些語言用**名目型別**（nominal typing）：型別的身分來自名字，一個類別要先寫 `implements Seat`，才能當成 `Seat` 使用。JavaScript 的世界裡，物件大多是當場用大括號寫出來的，或是從 JSON 解析來的，要求每個物件先報上名字，等於要求整個生態系重寫。

TypeScript 的任務是替已經存在的 JavaScript 加上型別，所以選了另一條路：**結構化型別**（structural typing），只比對形狀。這個決定影響很深。它讓你幾乎不用寫 `implements`，也讓某些錯誤溜得過去。這一章把兩面都做給你看。

## 先建立直覺

把型別想成徵才條件，把值想成來應徵的人。

- **名目型別**看的是證書：「需具備某某駕訓班結業證書」。會開車但沒有那張證書，不錄取。
- **結構化型別**看的是能力：「會開手排、會看地圖」。做得到就錄取，不問在哪裡學的。

由此可以推出一件初學時常弄反的事：**條件列得越多，符合的人越少**。

```
       所有應徵者
┌───────────────────────────────┐
│  { name }                      │   條件少，圈子大
│  ┌──────────────────────────┐  │
│  │ { name, capacity }        │  │   條件多，圈子小
│  │  ┌────────────────────┐  │  │
│  │  │ Room（四個條件）     │  │  │
│  │  └────────────────────┘  │  │
│  └──────────────────────────┘  │
└───────────────────────────────┘
```

小圈子裡的人一定也在大圈子裡，所以 `Room` 可以當成 `{ name }` 用，反過來不行。「可不可以指派」這個問題，就是在問「這個圈子是不是整個落在那個圈子裡」。

類比失準的地方：真人面試時，主管會追問履歷上沒寫的事。TypeScript 只看條件有沒有達成，多出來的通常不提。「通常」有一個例外，等一下會遇到。

## 只看形狀：會錯與不會錯

`lab/ch06/shape.ts`：

```ts
type Seat = { name: string; capacity: number };
const describe = (s: Seat): string => `${s.name} 可以坐 ${s.capacity} 人`;

const tokyo: Room = { id: "tokyo", name: "Tokyo", capacity: 12, equipment: ["投影機"] };
console.log(describe(tokyo)); // Room 沒有宣告自己是 Seat，照樣可以傳

class Taxi { name = "計程車"; capacity = 4; }
console.log(describe(new Taxi())); // 連 class 也一樣：只看它有哪些欄位

const phoneBooth = { name: "電話亭" };
describe(phoneBooth); // 錯 TS2741
```

> **語法速讀**：`type 名字 = …` 替一個型別取名，叫型別別名。`{ name: string; capacity: number }` 描述物件要有哪些欄位。它們只存在於檢查階段，執行時全部消失。

檢查這個目錄：

```bash
node ch06/lens.ts ch06
```

```text
ch06/shape.ts(14,10): error TS2741: Property 'capacity' is missing in type '{ name: string; }' but required in type 'Seat'.
```

三次呼叫只有電話亭被擋下。計程車跟會議室毫無關係，但它有名字、有容量，條件就算達成。

`lens.ts` 是這幾章共用的小工具。它執行真正的 `tsc`，再核對原始碼裡「// 錯 TS2741」這種註解：該錯的沒有錯、不該錯的錯了，都算失敗。所以你看到的錯誤代碼都是編譯器此刻說的。

### 代價一：意思不同、形狀相同，擋不住

```ts
type RoomId = string;
type PersonId = string;
const cancelAll = (owner: PersonId): string => `取消 ${owner} 的全部預約`;
const room: RoomId = "tokyo";
console.log(cancelAll(room)); // 會議室代號被當成人，沒有錯誤
```

```text
取消 tokyo 的全部預約
```

`RoomId` 和 `PersonId` 是同一個 `string` 的兩個暱稱。取名字有助於閱讀，對檢查毫無作用。要讓編譯器分得出來，得讓形狀真的不同，「進階」一節會做。

### 代價二：型別只說「至少有這些」

結構化型別允許多出欄位，所以拿到一個 `Room` 時，編譯器無法保證它**只有**那四個欄位。這解釋了一個很多人抱怨過的行為：

```ts
for (const key of Object.keys(tokyo)) {
  console.log(tokyo[key]); // 錯 TS7053
}
```

`Object.keys` 的回傳型別是 `string[]`，不會是 `("id" | "name" | …)[]`。編譯器在這裡很誠實：實際的物件可能帶著它不知道的鍵。

## 例外：剛寫出來的物件會多查一次

多出欄位是允許的，但排程板的表單如果這樣寫呢？

```ts
const base = { room: "tokyo", title: "週會", date: "2026-12-03", start: "09:00", end: "10:00" };
send({ ...base, bookedfor: "淑芬" }); // 錯 TS2561

const typo = { ...base, bookedfor: "淑芬" };
send(typo); // 同一個錯字，先存進變數就沒人管
```

```text
ch06/excess.ts(7,17): error TS2561: Object literal may only specify known properties, but 'bookedfor' does not exist in type 'BookingDraft'. Did you mean to write 'bookedFor'?
```

`bookedFor`（替誰訂）打成了小寫的 `bookedfor`。它是選填欄位，少了不算錯；多一個不認識的欄位，照結構化的規則也不算錯。怡君替淑芬訂的會議，就會變成怡君自己的。

所以 TypeScript 加了一條額外的規則，叫**多餘屬性檢查**（excess property check）：你直接寫在原地的物件字面值，不准有目標型別不認識的欄位。理由是，這個物件剛寫出來就交出去，別處沒有人會用到那個多的欄位，它八成是打錯字。先存進變數就不查了，因為那個變數可能還有別的用途。

> **審查時看哪裡**：選填欄位很多的設定物件，如果先組成變數、再傳進去，拼錯的選項不會有任何警告。看到這種寫法，請對方在變數上加標註，或用下面會講的 `satisfies`。

另有一條針對「全部選填」的補丁。`{ minCapacity?, equipment? }` 什麼都不要求，照理任何物件都符合。編譯器因此規定至少要對上一個欄位：

```text
ch06/excess.ts(16,8): error TS2559: Type '{ capacity: number; }' has no properties in common with type 'Filter'.
```

同一個檔案的最後兩行示範了漏洞：`{ minCapacity: 6, equipmnt: "投影機" }` 對上了一個，另一個拼錯就放行。

## 底層機制：型別是值的集合

「條件」這個比喻再往前一步，就是 TypeScript 運作的數學：**型別是值的集合，可指派就是子集合**。

| 型別 | 集合裡有什麼 |
|---|---|
| `never` | 什麼都沒有（空集合） |
| `"ready"` | 一個值 |
| `"loading" \| "ready" \| "failed"` | 三個值 |
| `string` | 所有字串 |
| `{ name: string }` | 所有帶著 `name` 字串的物件 |
| `unknown` | 所有的值 |

「哪個可以放進哪個」的表不用背。`ch06/matrix.ts` 產生 49 行指派，叫 `tsc` 每一格都試一次（列是來源，欄是目標）：

```text
從＼到   never    "ready"  string   {}       null     unknown  any
never    可       可       可       可       可       可       可
"ready"  -        可       可       可       -        可       可
string   -        -        可       可       -        可       可
{}       -        -        -        可       -        可       可
null     -        -        -        -        可       可       可
unknown  -        -        -        -        -        可       可
any      -        可       可       可       可       可       可
```

逐列看三件事：

- **`never` 那列全部是「可」**：空集合是任何集合的子集合。所以空陣列 `never[]` 可以放進任何陣列。[Ch 7](./07-narrowing.md) 會利用這一點，讓編譯器提醒你漏處理了哪種情況。
- **`unknown` 那列幾乎全部不行**：它誰都收，但拿出來時什麼都不能假設。適合用在「還沒檢查過的外來資料」。
- **`any` 那列違反規則**：如果 `any` 是所有的值，它就不該放得進 `string`；如果它是空集合，`string` 就不該放得進它。它兩邊都通，因為它的意思是「這裡不要檢查」。它在這張圖上沒有位置。

`{}` 那一欄也常被誤會。它不是「空物件」，而是「沒有任何條件」，字串也符合；只有 `null` 和 `undefined` 不行。

### 聯集與交集，方向容易弄反

```ts
type Both = Named & Sized;   // 交集：要求變多，符合的值變少
type Either = Named | Sized; // 聯集：要求變少，符合的值變多
```

`&` 讓物件的欄位變多，`|` 讓能直接使用的欄位變少。這聽起來像反的，因為「交集」「聯集」講的是值的集合，不是欄位的集合。用 `keyof`（取出一個型別的所有鍵）驗證：

```text
ch06/sets.ts:14  OnlyShared: never
ch06/sets.ts:16  AllKeys: "capacity" | "name"
```

`keyof Either` 是 `never`：拿到「有名字**或**有容量」的東西，你一個欄位都不能放心讀。要先問它是哪一種，這就是下一章的窄化。

## 推論：編譯器替你寫的那一半

你不必到處標註，編譯器會從值推出型別，策略是猜你**之後會不會改它**：

```ts
let method = "POST";
const fixed = "POST";
const request = { method: "POST", retries: 2 };
const frozen = { method: "POST", retries: 2 } as const;
```

```text
ch06/literal.ts:2  method: string
ch06/literal.ts:4  fixed: "POST"
ch06/literal.ts:6  request: { method: string; retries: number; }
ch06/literal.ts:8  frozen: { readonly method: "POST"; readonly retries: 2; }
```

（`lens.ts` 印出的「檔名:行號 名字: 型別」，等於你在編輯器裡把滑鼠移到那個名字上。）

`let` 之後可以重新賦值，所以放寬成 `string`。`const` 不會變，保留成字面值 `"POST"`。比較意外的是第三個：變數是 `const`，裡面的 `method` 卻被放寬，因為 `const` 只管變數本身，物件的欄位仍然可以改。於是：

```text
ch06/literal.ts(14,6): error TS2345: Argument of type 'string' is not assignable to parameter of type 'Method'.
```

`call(request.method)` 被拒絕，而你明明看到它就是 `"POST"`。加上 `as const`，等於宣告「整個物件我都不會改」，字面值就保留下來了。

### 標註、`satisfies`、`as` 三選一

替一張規則對照表寫型別，有三種寫法：

```ts
const annotated: Record<string, Rule> = { R1: { message: "時段重疊" } };
const checked = { R1: { message: "時段重疊" }, R2: { … } } satisfies Record<string, Rule>;
const forced = { R1: { mesage: "時段重疊" } as unknown as Rule };
```

> **語法速讀**：`Record<string, Rule>` 是「鍵為字串、值為 `Rule` 的物件」。`欄位?: string` 的問號表示可以不給。

| 寫法 | 有沒有檢查內容 | 變數最後的型別 | 適合 |
|---|---|---|---|
| `: T` 標註 | 有 | `T`，細節丟掉 | 函式參數、對外介面、之後會改的變數 |
| `satisfies T` | 有 | 推論出來的，細節保留 | 寫死在程式裡的設定與對照表 |
| `as T` | 幾乎沒有 | `T`，你說了算 | 剛做完執行期檢查、編譯器看不出來時 |

差別反映在讀取的時候：

```text
ch06/literal.ts:22  a: Rule | undefined
ch06/literal.ts:24  b: string
ch06/literal.ts(26,9): error TS2339: Property 'R9' does not exist on type '{ R1: { message: string; }; R2: { message: string; field: string; }; }'.
```

`a` 來自 `annotated.R9`。標註之後，編譯器只記得「鍵是任意字串」，讀不存在的 `R9` 也不算錯；`| undefined` 是 `noUncheckedIndexedAccess` 補上的提醒（這個選項的實測見 [agentic_verification Ch 7](../../ai/agentic_verification/07-type-systems-as-guardrails.md)）。`checked` 記得只有 R1 和 R2，讀 `R9` 當場報錯，`R2.field` 也知道一定存在。

`forced` 那行把 `message` 拼錯了，沒有任何訊息。`as` 是你對編譯器作保，保錯了由執行期承擔。

### 不用 `enum` 的寫法

[Ch 0](./00-environment-setup.md) 說過本課不用 `enum`，因為它不能靠剝掉型別來執行。用剛學的兩樣東西就能替代：

```ts
export const ERROR_TEXT = { "E-4012": "欄位有誤", "E-4090": "時段被訂走了", "E-4030": "不是你的預約" } as const;
export type ErrorCode = keyof typeof ERROR_TEXT;
```

```text
ch06/literal.ts:32  ErrorCode: "E-4012" | "E-4030" | "E-4090"
```

> **語法速讀**：型別位置上的 `typeof 變數` 取得那個變數的型別，和執行期的 `typeof` 運算子同名但不同事。

物件留在執行期，可以查表、可以列舉；型別從它推導出來，兩邊不會不同步。加一個錯誤碼只改一個地方。

## 函式的方向是反的

把函式當成值傳來傳去，在前端是日常：每個 `onClick` 都是。函式之間誰能頂替誰，要分兩半看。回傳值是正常方向；**參數是反過來的**。

想像你要找一個「處理預約」的人。來了一位說「我只要知道開始和結束時間就能工作」，可以錄用，因為預約裡有這兩樣。來了另一位說「我一定要看到備註才能工作」，不能錄用，因為不是每筆預約都有備註。

```ts
const f1: OnBooking = logSlot; // 要求比較少的函式，可以頂替要求比較多的
const f2: OnBooking = logNote; // 錯 TS2322
```

```text
ch06/variance.ts(12,7): error TS2322: Type '(b: Mine) => void' is not assignable to type 'OnBooking'.
  Types of parameters 'b' and 'b' are incompatible.
    Type 'Booking' is not assignable to type 'Mine'.
      Property 'note' is missing in type 'Booking' but required in type '{ note: string; }'.
```

看第三行：外層是「`logNote` 不能給 `OnBooking`」，裡面卻變成「`Booking` 不能給 `Mine`」，順序調換了。這種「裡外方向相反」的性質叫**逆變**（contravariance），回傳值那種同方向的叫**共變**（covariance）。名詞可以查，「參數要反過來想」要記得。

### 同一件事，換個寫法就不查

```ts
type StrictSink = { push: (b: Booking) => void }; // 屬性寫法
type LooseSink = { push(b: Booking): void };      // 方法寫法
const strict: StrictSink = { push: logNote }; // 錯 TS2322
const loose: LooseSink = { push: logNote };   // 沒有錯誤
```

兩個型別描述的是同一個東西，執行起來也沒有差別。但方向檢查（`strictFunctionTypes`，屬於 `strict`）只管屬性寫法。官方文件說明了原因：開發這項檢查時，發現大量既有的 class 繼承關係本來就不安全，連 DOM 的型別都有，全部報錯的話沒有人能升級。

實務上的結論：自己定義 callback 時，用屬性寫法 `onChange: (e: LiveEvent) => void`，保護比較完整。

## 失敗案例：四種全綠卻會炸的寫法

`ch06/unsound.ts` 沒有任何型別錯誤。執行它：

```text
陣列可變又共變：Cannot read properties of undefined (reading 'toFixed')
方法參數雙向：Cannot read properties of undefined (reading 'trim')
any 會傳染：Cannot read properties of null (reading 'split')
斷言說了算：Cannot read properties of undefined (reading 'trim')
```

後兩段是你主動關掉檢查（`any`、`as`）。前兩段沒有，尤其第一段看起來非常正常：

```ts
const rooms: Room[] = [];
const named: { name: string }[] = rooms; // Room[] 當成「有名字的東西」的陣列
named.push({ name: "走廊" }); // 對 named 來說合法
return rooms[0]?.capacity.toFixed(0); // 對 rooms 來說，capacity 一定是數字
```

每一行單獨看都合理。問題在於 `named` 和 `rooms` 是同一個陣列的兩個名字（[Ch 4](./04-modern-javascript.md) 的參考），其中一個名字的條件比較寬，從那裡塞進去的東西，另一個名字不知道。

嚴格的做法是禁止「可以寫入的陣列」這樣轉型。TypeScript 選擇允許，因為把 `Room[]` 傳給收 `{ name: string }[]` 的函式太常見了，而大多數函式只讀不寫。官方的設計目標把這件事列在「不追求」的清單裡：不追求可證明正確的型別系統，在正確與生產力之間取平衡。

你可以自己把這個洞補起來：只讀不寫的參數標成 `readonly { name: string }[]`，`push` 就會被拒絕。

所以「型別檢查通過」該理解成**沒有發現矛盾**，不是**證明沒有錯**。

## 讀懂長訊息

`ch06/message.ts` 把一筆 `start` 寫成數字 `900` 的資料傳進去，得到六行：

```text
ch06/message.ts(7,17): error TS2345: Argument of type '{ day: string; items: { id: number; room: string; title: string; date: string; start: number; end: string; owner: string; bookedFor: null; version: number; }[]; }' is not assignable to parameter of type '{ day: string; items: Booking[]; }'.
  Types of property 'items' are incompatible.
    Type '{ id: number; room: string; title: string; date: string; start: number; end: string; owner: string; bookedFor: null; version: number; }[]' is not assignable to type 'Booking[]'.
      Type '{ id: number; room: string; title: string; date: string; start: number; end: string; owner: string; bookedFor: null; version: number; }' is not assignable to type 'Booking'.
        Types of property 'start' are incompatible.
          Type 'number' is not assignable to type 'string'.
```

從上往下讀會先撞到一整牆的型別。換個順序：

1. **先讀最後一行**，那是真正的矛盾：給了 `number`，要的是 `string`。
2. **往上只挑「Types of property」**，由外到內串成路徑：`items` → `start`。
3. **最後看第一行的位置**，知道是哪一次呼叫。

三步得到「`items` 裡某一筆的 `start` 應該是字串」。每一層縮排都是在比較更裡面的一層形狀，這個結構本身就是結構化比對的執行紀錄。

## 對比與取捨

| | TypeScript | Java／C# | Go |
|---|---|---|---|
| 憑什麼算相容 | 形狀 | 宣告的名字與繼承關係 | 介面看方法集合；具名的 struct 之間看名字 |
| 要不要先宣告關係 | 不用 | 要（`implements`） | 不用 |
| 替別人的型別補上介面 | 直接寫，立刻相容 | 要包一層轉接 | 直接寫，立刻相容 |
| 同形狀、不同意思 | 分不出來 | 分得出來 | 具名型別分得出來 |
| 執行期查得到型別 | 查不到 | 查得到 | 查得到 |

結構化的好處集中在**接合處**：元件的 props、API 的回應、別人套件的物件，不用互相認識就能接上。代價集中在**領域概念**：代號、金額、已驗證的輸入，看起來都是 `string` 或 `number`。常見的分配是平常靠形狀，只對弄混會出事的少數幾種值加上區分。

## 踩雷集錦

1. **「取了別名就是新的型別」**：`type RoomId = string` 只是暱稱。函式收 `PersonId`，你傳 `RoomId`，不會有錯誤。
2. **「`&` 是合併，所以隨便併」**：同名欄位的型別衝突時，交集算出來是 `never`（`string & number` 就是）。錯誤不會出現在你寫 `&` 的地方，會出現在很遠的某次指派，訊息說什麼都不能給 `never`。
3. **用 `any` 當「還不知道」**：`any` 會沿著每一次讀取往外傳，最後連宣告成 `number` 的變數裡都可能是 `undefined`。還不知道就寫 `unknown`，編譯器會要求你檢查過才能用。
4. **為了消掉紅線加 `as`**：`as` 不會轉換任何東西，執行期的值一點都沒變。code review 看到它，問一句「旁邊哪一行證明這是對的？」
5. **所有變數都標上型別**：`const n: number = 3` 沒有增加保護，還可能丟掉推論出的細節。標在邊界上（函式參數、匯出的函式、空陣列），中間交給推論。
6. **以為 `{}` 是空物件**：它接受字串和數字。要表達「某個物件」，寫 `Record<string, unknown>` 或 `object`。

## 進階：再往深一層

### 讓形狀真的不同

需要名目型別的效果時，有兩種做法，`ch06/nominal.ts` 都有。

第一種是 class 加私有欄位。兩個 class 內容一模一樣，都有 `#value`：

```text
ch06/nominal.ts(12,7): error TS2322: Type 'RoomCode' is not assignable to type 'PersonCode'.
  Property '#value' in type 'RoomCode' refers to a different member that cannot be accessed from within type 'PersonCode'.
```

私有欄位屬於宣告它的那個 class，於是 class 只要帶著私有欄位，比對就變成看名字。這是結構化規則裡刻意留的例外。

第二種是**品牌型別**（branded type），在字串上交集一個只存在於型別裡的標籤：

```ts
declare const tag: unique symbol;
type RoomId = string & { readonly [tag]: "RoomId" };
type PersonId = string & { readonly [tag]: "PersonId" };
```

```text
ch06/nominal.ts(23,11): error TS2345: Argument of type 'RoomId' is not assignable to parameter of type 'PersonId'.
```

執行時它就是普通的字串，可以直接放進 JSON。產生它的函式要負責檢查，並把整個專案唯一的一次 `as` 收在裡面。完整的做法與被繞過的方式，[agentic_verification Ch 7](../../ai/agentic_verification/07-type-systems-as-guardrails.md) 有專節。

### 用 TypeScript 的 API 問型別

`lens.ts` 印得出型別，靠的是 7.1 新的 API：從 `typescript/sync` 建立一個快照，再向檢查器詢問某個位置的型別。檢查器本身是 Go 寫的執行檔，Node 透過行程間通訊問它問題，所以用完要關閉，程式裡的 `using` 就是做這件事（[Ch 4](./04-modern-javascript.md)）。以前直接操作編譯器物件的工具，要改成這種一問一答的寫法，這是許多工具還在搬家的原因之一。

## 動手練習

1. **先預測再執行**。下面四行，哪幾行會錯？放進 `lab/my-types/a.ts`，再把 `ch06/tsconfig.json` 複製過去，用 `npx tsc -p my-types` 檢查。

   ```ts
   const a: { name: string } = { name: "Seoul", capacity: 4 };
   const seoul = { name: "Seoul", capacity: 4 };
   const b: { name: string } = seoul;
   const c: object = "Seoul";
   const d: {} = "Seoul";
   ```

   <details>
   <summary>參考解答</summary>

   `a` 和 `c` 錯。`a` 是剛寫出來的字面值，觸發多餘屬性檢查；`b` 內容相同但先存進變數，放行。`object` 指「不是原始值」，字串不符合；`{}` 沒有條件，字串符合。

   </details>

2. **把洞補起來**。把 `unsound.ts` 第一段的 `named` 改成 `readonly { name: string }[]`，跑 `node ch06/lens.ts ch06 unsound`。錯誤出現在哪一行？為什麼不是指派的那一行？

   <details>
   <summary>參考解答</summary>

   出現在 `named.push(…)`，訊息是 TS2339，`push` 不存在於 `readonly` 陣列。指派本身是安全的：把陣列當成唯讀來看，不會弄壞原本的主人。危險的是後來的寫入，所以錯誤落在寫入那行。做完記得改回來。

   </details>

3. **找出專案裡的保證人**。在 `lab/app/src` 搜尋 ` as `，你會找到 `api.ts` 的 `body as T`。照「踩雷 4」的問句檢查它：旁邊哪一行證明這是對的？

   <details>
   <summary>參考解答</summary>

   沒有。`request<Room[]>(…)` 裡的 `Room[]` 是呼叫的人自己宣稱的，後端送什麼來都會被當成 `Room[]`。這就是 FE-05，[Ch 10](./10-runtime-validation.md) 處理。

   </details>

## 本章重點整理

- TypeScript 比對形狀，不比對名字；條件越多的型別，符合的值越少。
- 可指派就是子集合：`never` 在最裡面，`unknown` 在最外面，`any` 不遵守規則。
- 多餘屬性檢查只針對剛寫出來的字面值，先存進變數就失效。
- 寫死的設定用 `satisfies`，對外介面用標註，`as` 旁邊要有證據。
- 函式參數的方向相反；方法寫法不檢查方向。
- 通過檢查代表沒有發現矛盾，不代表不會出錯。

## 自我檢核

- [ ] 能不看表，說明為什麼 `Room` 可以傳給收 `{ name: string }` 的函式，反過來不行
- [ ] 能向同事解釋：同一個錯字，為什麼有時候被抓到、有時候沒有
- [ ] 能說出 `unknown` 和 `any` 的差別，並各舉一個該出現的場合
- [ ] 拿到一則六行的錯誤訊息，能在十秒內說出是哪個欄位
- [ ] 能舉出一段型別全部正確、執行時卻會炸的程式，並說出 TypeScript 為什麼允許

## 延伸閱讀

- **[Type Compatibility](https://www.typescriptlang.org/docs/handbook/type-compatibility.html)** — TypeScript Handbook
  - **讀哪裡**：開頭到「Function Parameter Bivariance」；「A Note on Soundness」只有一段，值得讀兩次
  - **學到什麼**：結構化比對的官方規則，以及哪些不安全是刻意留下的
  - **前提知識**：讀完本章
- **[TypeScript Design Goals](https://github.com/microsoft/TypeScript/wiki/TypeScript-Design-Goals)** — TypeScript 團隊
  - **讀哪裡**：整頁，兩分鐘；重點在「Non-goals」
  - **學到什麼**：很多「為什麼它不這樣設計」的答案都在這張清單上
  - **前提知識**：無
- **[Object Types：Excess Property Checks](https://www.typescriptlang.org/docs/handbook/2/objects.html#excess-property-checks)** — TypeScript Handbook
  - **讀哪裡**：這一小節，以及後面的「Intersection Types」
  - **學到什麼**：官方建議的三種處理方式，以及什麼時候該改的是型別宣告
  - **前提知識**：讀完本章
- **[TSConfig：strictFunctionTypes](https://www.typescriptlang.org/tsconfig/strictFunctionTypes.html)** — TypeScript 文件
  - **讀哪裡**：整節很短，看它比較函式寫法與方法寫法的兩個範例
  - **學到什麼**：方法例外的官方理由
  - **前提知識**：本章「函式的方向是反的」

聯集型別目前有點尷尬：能裝的東西變多了，能直接讀的欄位卻變少，`keyof Either` 甚至是空的。下一章把它變成最好用的工具，拿來描述畫面在「讀取中、有資料、失敗」之間的狀態。

→ [Ch 7 — 窄化與可辨識聯集：讓不可能的狀態寫不出來](./07-narrowing.md)
