# Ch 10 — 執行期邊界：型別擋不住網路送來的東西

> **目標**：能指出一個前端程式有哪些資料入口、在入口做執行期檢查，並替「一筆資料壞掉」選一種處理方式，說得出代價。

> **環境**：`lab/`、TypeScript 7.1.2、Node 26.11、zod 4.6.7。重跑全部輸出：`bash ch10/run.sh`，約十二秒，最後會短暫開瀏覽器。計時數字是在 Apple silicon 筆電上量的，你的會不同。

## 為什麼需要這個？

排程板上線後收到一則回報：「12 月 3 日打不開，其他天都正常。」用假後端的 `dirty` 種子可以重現：

```text
FE-05 重現  壞資料一路走到畫面深處才爆
      Cannot read properties of null (reading 'split')
FE-06 重現  一筆壞資料，整頁空白
      #root 是空的
```

那天有一筆從舊系統匯入的預約，`start` 是 `null`。`shared/domain.ts` 寫著 `start: string`，`tsc` 全部通過，沒有人說謊，也沒有人檢查。

這則錯誤訊息最麻煩的是位置。它說有人對 `null` 呼叫了 `split`，那是 `toMinutes` 做的事，被畫格子的元件呼叫，資料則是更早之前由 `api.ts` 收進來的。查的人會從畫面開始找，而畫面的程式沒有錯。真正放行的是這一行：

```ts
return body as T;
```

[Ch 8](./08-generics.md) 說過，只出現在回傳值的 `T` 等於藏起來的 `as`。前面四章的型別都建立在「資料真的長那樣」之上，這一章把那個前提補起來。

## 先建立直覺

想像超市後門的收貨區。貨車送來一批雞蛋，附一張送貨單，寫著「12 箱，完好」。

- **型別是送貨單**。它描述應該收到什麼，貨有沒有破，它不知道。
- **`as Booking[]` 是看著送貨單簽收**，沒有開箱。
- **執行期檢查是開箱清點**。過了這一關的貨才進倉庫，之後店員從倉庫拿貨上架，不用每一箱再打開看。

```
        外面                 收貨區                裡面
  網路 ───────┐
  localStorage ┤        ┌─────────────┐      ┌──────────────┐
  網址 ────────┼─unknown─▶│ 開箱檢查    │─Booking─▶│ 元件、計算   │
  postMessage ─┤        │ 壞的在這裡停 │      │ 不用再檢查   │
  環境變數 ────┘        └─────────────┘      └──────────────┘
                         信任邊界
```

這條線叫**信任邊界**（trust boundary）。位置比檢查的寫法重要：檢查集中在門口，裡面才能放心使用型別；檢查散在各處，每個人都不確定別人查過沒有。

類比失準的地方：收貨員看得出蛋破了，即使清單上沒寫要看。程式的檢查只看你寫下的項目，沒寫的就算壞了也放行。

## 有哪些門，門口的編譯器知道多少

`ch10/entrances.ts` 把常見的入口排在一起，讓編譯器說出它看到的型別：

```text
ch10/entrances.ts:6  body: any
ch10/entrances.ts:12  saved: string | null
ch10/entrances.ts:14  draft: any
ch10/entrances.ts:16  date: string | null
ch10/entrances.ts:19  message: any
ch10/entrances.ts:26  port: string | undefined
ch10/entrances.ts:28  base: any
ch10/entrances.ts:33  e: unknown
```

| 入口 | 來源 | 編譯器給的型別 | 誰可能改壞它 |
|---|---|---|---|
| `await res.json()` | 網路 | `any` | 後端改版、閘道、匯入的舊資料 |
| `localStorage.getItem` | 瀏覽器儲存 | `string \| null` | 你自己的舊版程式、使用者 |
| `JSON.parse(…)` | 上面任何一種 | `any` | 同上 |
| `URLSearchParams.get` | 網址 | `string \| null` | 任何貼連結的人 |
| `event.data` | `postMessage` | `any` | 其他視窗與嵌入的頁面 |
| `process.env.X` | Node 的環境變數 | `string \| undefined` | 部署設定 |
| `import.meta.env.X` | Vite 建置時代入的變數 | `any` | 部署設定 |

分成兩類看。回傳 `string | null` 的那幾個算誠實：它承認可能沒有，內容則要你自己解讀。回傳 `any` 的是真正的破口，因為 [Ch 6](./06-structural-typing.md) 說過 `any` 可以指派給任何型別：

```ts
export const asserted = JSON.parse('[{"id":7}]') as Booking[];
export const annotated: Booking[] = JSON.parse('[{"id":7}]');
```

兩行都編得過。第二行連 `as` 都沒有，看起來像正常的型別標註，搜尋 `as` 的 code review 找不到它。

`JSON.parse` 為什麼不回傳 `unknown`？它的宣告比 `unknown`（TypeScript 3.0 才有）更早，現在改掉會讓大量既有程式報錯。實務做法是自己在門口把它轉過來，一個字就夠：

```ts
const body: unknown = await res.json();
```

加上這個標註之後，不檢查就用會得到 TS18046，編譯器從此站在你這邊。`catch (e)` 的 `e` 在 `strict` 之下已經是 `unknown`，道理相同。

`postMessage` 多一道手續：別的網站也能對你的視窗送訊息，所以要先核對 `event.origin` 是不是你認得的來源，再檢查格式。[MDN](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage) 的建議是兩件都做，因為你信任的網站也可能被入侵。

## 第一種檢查：手寫守衛

[Ch 7](./07-narrowing.md) 教過型別守衛，拿來檢查一筆預約：

```ts
export function isBookingLazy(v: unknown): v is Booking {
  return typeof v === "object" && v !== null && "id" in v; // 只看了 id，照樣編得過
}
```

這個函式承諾 `v is Booking`，實際上只看了 `id`。編譯器沒有意見，它相信你的回傳型別。執行 `node ch10/guard.ts`：

```text
守衛說是 Booking，下一行就壞：Cannot read properties of undefined (reading 'split')
```

寫完整的守衛（`ch10/by-guard.ts`）約八行，能用，體積也最小。問題在時間：`Booking` 三個月後多一欄，型別改了，守衛沒改，沒有任何東西會變紅。又是同一件事寫了兩次。

我們要的是反過來：**先寫檢查，型別由檢查算出來**。

## 第二種檢查：自己寫一個迷你 schema 庫

schema 在這裡指「一份描述形狀、執行時能拿來檢查的值」。型別編譯完就消失，schema 是普通的 JavaScript，會留下來。

先決定一個 schema 是什麼。最小的答案是一個函式：

```ts
export type Issue = { path: string; message: string };
export type Result<T> = { ok: true; data: T } | { ok: false; issues: Issue[] };
export type Schema<T> = (input: unknown, path?: string) => Result<T>;
export type Infer<S> = S extends Schema<infer T> ? T : never;
```

收 `unknown`，成功就交出 `T`，失敗就交出問題清單。`path` 記錄現在走到哪，錯誤訊息才說得出 `[2].start` 這種位置。`Infer` 是 [Ch 9](./09-conditional-mapped-types.md) 的老朋友，把 `T` 從函式裡取出來。

最底層是檢查單一值：

```ts
export const string: Schema<string> = (v, path = "") => (typeof v === "string" ? good(v) : expected("string", path, v));
export const nullable = <T>(inner: Schema<T>): Schema<T | null> => (v, path) => (v === null ? good(null) : inner(v, path));
```

`string` 本身就是 schema。`nullable` 收一個 schema，還你一個放寬的 schema。整個庫都是這種「小的包成大的」，最重要的一塊是物件：

```ts
export const object = <S extends Record<string, Schema<unknown>>>(shape: S): Schema<{ [K in keyof S]: Infer<S[K]> }> => (v, path = "") => {
  if (typeof v !== "object" || v === null || Array.isArray(v)) return expected("物件", path, v);
  const source = v as Record<string, unknown>; // 上一行確認過是物件；欄位的值仍然是 unknown
  const data: Record<string, unknown> = {}, issues: Issue[] = [];
  for (const [key, field] of Object.entries(shape)) {
    const r = field(source[key], path ? `${path}.${key}` : key);
    if (r.ok) data[key] = r.data; else issues.push(...r.issues);
  }
  // 每個欄位都由對應的 schema 檢查過才會走到這裡；迴圈的進度編譯器跟不上，所以用斷言。
  return issues.length ? { ok: false, issues } : good(data as { [K in keyof S]: Infer<S[K]> });
};
```

型別那一行是 Ch 9 的映射型別：走過 `shape` 的每個鍵，把 schema 換成它檢查的型別。執行期那一段也走過同樣的鍵，逐一檢查。**同一個 `shape`，型別和檢查各走一遍**，兩邊不可能對不上。

`as` 沒有完全消失，還剩兩個，但從「每個呼叫 API 的地方各一個」縮到「庫裡的兩行」，旁邊寫得出理由，也測得到。

另外還有 `number`、`array`、`optional`、`unknown` 和加規則用的 `refine`，全部在 `ch10/app/src/schema.ts`，四十幾行。用起來：

```ts
const time = refine(string, (v) => /^([01]\d|2[0-3]):[0-5]\d$/.test(v), "要 HH:mm");
const booking: Schema<Booking> = refine(
  object({
    id: number, room: string, title: string, date: string, start: time, end: time,
    owner: string, bookedFor: nullable(string), version: number,
  }),
  (b) => toMinutes(b.start) < toMinutes(b.end), "結束要晚於開始",
);
```

### 漏寫一欄會怎樣

故意拿掉 `start`，推導出來的型別就少一欄，指派給 `Booking` 的地方立刻被點名：

```text
ch10/guard.ts(21,17): error TS2741: Property 'start' is missing in type '{ id: number; room: string; title: string; date: string; end: string; owner: string; bookedFor: string | null; version: number; }' but required in type 'Booking'.
```

手寫守衛漏掉同一欄，沒有人出聲。差別就在這裡。

同一筆殘缺資料 `{"id":7}` 交給 schema，得到的是清單，不是例外：

```text
schema 說：8 個問題，第一個是 room 要 string，收到 undefined
```

## 底層機制：驗證和解析差在回傳值

守衛回傳「是或不是」，schema 回傳「一份新的資料」。Alexis King 在 2019 年的文章裡把這個差別寫成一句口訣：**parse, don't validate**（要解析，不要只驗證）。

兩者可以做一樣的檢查，差在**學到的事有沒有留下來**。只驗證的函式查完就忘了，後面的程式收到的型別和查之前一樣，於是有人再查一次，或以為別人查過。解析把知識寫進回傳型別：手上拿著 `Booking`，就代表它過了門口。

```
驗證  unknown ──▶ true / false       後面拿的還是原來那份
解析  unknown ──▶ Booking 或 Issue[]  後面拿的是檢查過的新資料
```

這個差別量得到。`ch10/compare.ts` 給一筆多了 `color` 欄位的預約，四種寫法都接受，交出來的東西卻不同：

```text
      手寫交出的資料還帶著 color
      迷你庫交出的資料沒有 color
      zod/mini交出的資料沒有 color
      zod交出的資料沒有 color
```

手寫守衛交還原來的物件，沒看過的欄位跟著進來。解析則從空物件開始，只抄檢查過的欄位。後端不小心多傳了內部欄位時，後者不會讓它流進元件或被存進 `localStorage`。

丟掉沒看過的欄位還有一個好處：後端可以放心加欄位，舊版前端不會因此壞掉。想要「多一欄就拒絕」，Zod 另有 `z.strictObject`，適合檢查設定檔，不適合檢查會演進的 API。

## 換成 Zod

自己寫是為了看懂原理。實務上多半用現成的套件，寫法幾乎一樣（`ch10/by-zod.ts`）：

```ts
export const schema = z.object({
  id: z.number(), room: z.string(), title: z.string(), date: z.string(), start: time, end: time,
  owner: z.string(), bookedFor: z.string().nullable(), version: z.number(),
}).refine((b) => toMinutes(b.start) < toMinutes(b.end), "結束要晚於開始");
```

對照表：`Infer` → `z.infer`，回傳 `Result` 的呼叫 → `safeParse`，失敗就丟例外 → `parse`，`issues` 同名。

兩邊真的一致嗎？拿十筆樣本，四種寫法各跑一次：

```text
通過  start 是 null：四種都拒絕
通過  start 是 "9:00"：四種都拒絕
通過  結束早於開始：四種都拒絕
通過  少了 version：四種都拒絕
通過  bookedFor 是空字串：四種都接受
通過  迷你庫與 zod 指出相同的位置：start、version
通過  換成只看 id 的檢查，樣本抓得到：5 筆結論不同
```

最後一行把其中一種換成前面那個偷懶的守衛，確認樣本分得出好壞。樣本如果全是正常資料，四種寫法永遠一致，測了等於沒測。

「bookedFor 是空字串」四種都接受，值得停一下。代訂對象是空的，合理嗎？schema 忠實執行你寫的規則，這條規則沒有人想過。寫 schema 時會冒出一串這種問題，它們都是產品問題。

### 大小與時間

| 寫法 | gzip 後 | 你得到什麼 |
|---|---|---|
| 手寫守衛 | 0.3 kB | 是或不是 |
| 迷你庫 | 0.6 kB | 加上推導型別、錯誤位置、新物件 |
| `zod/mini` | 5.1 kB | 加上完整的型別種類、維護者、生態系 |
| `zod` | 23.4 kB | 再加上方法串接的寫法與內建英文訊息 |

`zod` 的方法都掛在 schema 物件上，打包工具沒辦法判斷哪些用不到。`zod/mini` 把方法改成獨立函式，`z.nullable(z.string())` 取代 `z.string().nullable()`，沒用到的就能刪掉。Zod 官方的建議是多數情況用一般版本就好，理由是多 10 kB 只有在很慢的行動網路上才感覺得到。

排程板現在的首頁已經含有 `zod`，因為報表靜態匯入了它（FE-10）。[Ch 35](./35-code-splitting.md) 會把報表切出去；如果這時 `api.ts` 也用 `zod`，它就得留在首頁，切了等於沒切。所以本課的修正版用迷你庫，整個排程板從 91.8 變成 92.5 kB。你的專案如果要檢查的形狀比較多，選 `zod/mini` 比較划算，自己維護驗證庫的成本不會寫在 bundle size 裡。

時間拿 `JSON.parse` 當尺，中位數：

| 資料 | `JSON.parse` | 手寫 | 迷你庫 | zod |
|---|---|---|---|---|
| 60 間會議室的一天，302 筆，41 kB | 0.2 ms | 0.2 ms | 0.5 ms | 0.5 ms |
| 10,000 筆，1.4 MB | 7 ms | 8 ms | 14 ms | 11 ms |

檢查和解析 JSON 是同一個量級，因為兩者都要走過每一個值。幾百筆時可以忽略。上萬筆時會佔到一個畫面更新的時間（16.7 毫秒），但一次把一萬筆送到瀏覽器，要先處理的通常是分頁。

## 修好 FE-05

`ch10/app/src/api.ts` 讓 `request` 多收一個 schema，`T` 從此有了來源：

```ts
async function request<T>(path: string, schema: Schema<T>, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, { ...init, headers: { "content-type": "application/json", ...init.headers } });
  // 閘道故障時可能收到 HTML，解析失敗也要保留狀態碼。
  const body: unknown = await res.json().catch((e: unknown) => { if (e instanceof SyntaxError) return undefined; throw e; });
  if (!res.ok) {
    const failure = apiError(body);
    throw new RequestFailed(res.status, failure.ok ? failure.data : { code: `HTTP ${res.status}` });
  }
  const r = schema(body);
  if (!r.ok) throw new BadResponse(path, r.issues);
  return r.data;
}
```

`T` 現在出現兩次，參數一次、回傳一次，符合 Ch 8 的口訣。忘記給 schema 就編不過。

錯誤回應也要檢查，這常被漏掉。v1 寫的是 `body as ApiError`，它假設失敗時收到的是自家後端的 JSON。實際上請求可能死在半路的閘道，收到一頁 HTML。`ch10/replies.ts` 用假的 `fetch` 比較兩版：

```text
502，閘道回 HTML
  v1    SyntaxError：Unexpected token '<', "<html>Bad "... is not valid JSON
  修正版  RequestFailed：HTTP 502
200，多包了一層
  v1    當成正常資料：{"rooms":[]}
  修正版  BadResponse：/api/rooms 的回應格式不對：最外層 要 陣列，收到 object
```

第一種，v1 把「閘道掛了」報成「JSON 語法錯誤」，看到的人會去查後端的序列化。第二種，v1 當成成功，錯誤要等元件呼叫 `rooms.map` 才發生。

`BadResponse` 的訊息放了位置和型別，沒有放資料內容。會議主旨可能寫著面試者的名字，錯誤訊息最後常會送到監控系統，不該把它一起帶過去。

## 一筆壞掉，另外兩筆怎麼辦

那天有三筆預約，壞了一筆。`ch10/policy.ts` 試三種做法：

```text
整批退回：一筆都不顯示，畫面要說「載入失敗」
丟掉壞的：顯示 2 筆；Seoul 看起來整天空著
修補：顯示 3 筆；Seoul 看起來 08:00–12:00 有人
```

很多教學停在「丟掉壞的」，因為畫面看起來最正常。但壞的那筆是一場真實的會議，只是開始時間遺失了。丟掉它，怡君看到 Seoul 早上沒有人，就會去訂。接著發生的事我一開始沒料到：

```text
訂 Seoul 11:00–11:30：400 E-4000
訂 Seoul 13:00–13:30：201 訂到了
```

後端檢查重疊時，也被同一筆 `null` 絆倒，回了一個意思是「請求格式壞掉」的代碼。怡君的請求沒有問題，畫面也顯示空著，卻怎麼訂都失敗。前端把壞資料藏起來，把一個看得見的問題變成看不懂的問題。

| 做法 | 使用者看到 | 風險 | 適合 |
|---|---|---|---|
| 整批退回 | 載入失敗 | 一筆錯賠上全部 | 少一筆就會算錯：總額、庫存、權限 |
| 丟掉，並說明少了幾筆 | 其餘資料＋提示 | 提示沒做的話，等於隱瞞 | 每筆各自獨立的清單 |
| 修補 | 看起來完整 | 猜錯會變成假資料 | 預設值有共識，例如沒有設備＝空陣列 |

修正版選第二種，和參考答案一致：留下看得懂的，用 `console.warn` 記下壞掉的位置。`getBookings` 的回傳型別不變，所以畫面上的提示還沒做，等 [Ch 26](./26-server-state-cache.md) 有了統一的資料層再補。你在自己的專案做這個決定時，**「有幾筆沒顯示」要讓使用者看得到**，否則寧可整批退回。

疊上修正，再跑一次重現腳本：

```text
FE-05 沒有重現  壞資料一路走到畫面深處才爆
      沒有未處理的例外
FE-06 沒有重現  一筆壞資料，整頁空白
      其餘畫面還在
```

FE-06 也消失了，但它**沒有修好**。它的根本原因是「元件丟出例外時沒有人接住」，現在少了一個觸發的來源，下一個來源出現時照樣整頁空白。錯誤邊界留給 [Ch 29](./29-error-boundaries.md)。看到症狀消失，先問是原因沒了，還是這次沒踩到。

## 對比與取捨

前後端都用 TypeScript 時，很自然會想共用同一份 schema：

| 做法 | 好處 | 代價 |
|---|---|---|
| 前後端匯入同一個 schema 模組 | 改一處，兩邊的 `tsc` 一起變紅 | 只適用同語言、同倉庫；後端的規則與訊息會跟著進瀏覽器 |
| 後端出規格檔（OpenAPI、JSON Schema），前端產生程式碼 | 後端語言不限，規格能給別的團隊用 | 多一個產生步驟，要確保它沒有過期 |
| 前端自己寫，只檢查用到的欄位 | 後端改了沒用到的欄位，前端不受影響 | 兩邊各寫一次，靠測試對齊 |

共用 schema 有一個容易忽略的陷阱：它讓人以為兩邊永遠同版本。怡君的排程板整天開著，瀏覽器裡跑的是早上九點的程式。下午後端允許 `bookedFor` 是陣列，新的 schema 前後端都改好了，型別全部通過，怡君畫面上的舊程式仍然會拒收。

所以共用與否都要遵守同一條規則：**回應可以加欄位，不要改變既有欄位的意思**；真的要改，讓新舊兩種格式並存一段時間。

還有一件事，schema 共用了也不能省：前端檢查回應，是為了自己不要壞掉；後端檢查請求，是為了安全。任何人都能不經過你的畫面直接送請求，前端的檢查對他們沒有作用。

## 踩雷集錦

1. **以為型別標註會檢查資料**：`const rooms: Room[] = await res.json()` 沒有 `as`，看起來很正派，效果和 `as` 相同。搜尋破口時，`as`、`any`、`JSON.parse`、`.json()` 都要查。
2. **`localStorage` 是自己寫的，所以可以信任**：寫的人是**上一版**的你。改過草稿的欄位名稱之後，回訪的使用者帶著舊格式進來，而且每次重新整理都會再壞一次，直到清掉儲存空間。
3. **在型別裡寫 `Date`**：JSON 沒有日期，`Date` 經過 `JSON.stringify` 會變成字串。型別寫著 `createdAt: Date`，執行時呼叫 `getTime()` 就壞。邊界上收字串，要用時再明確轉換。
4. **檢查得太嚴**：把 `equipment` 限定成今天已知的四種設備，後端新增第五種時整頁載入失敗。先問這個欄位不認得時會不會造成錯誤的行為；只是拿來顯示，就收 `string`。
5. **到處都檢查**：每個元件開頭都 `safeParse` 一次，表示沒有人知道邊界在哪。過了門口就信任型別，把力氣留在門口。

## 進階：再往深一層

### Zod 怎麼更快，以及為什麼會碰到 CSP

Zod 4.6 有 `z.compile(schema)`：把 schema 攤平成一段沒有迴圈的程式碼，用 `new Function` 在執行時建立，失敗時才退回一般流程產生錯誤訊息。`cost.ts` 量到上萬筆時從約 11 毫秒降到約 8 毫秒，和手寫差不多。官方文件的數字是欄位愈多差距愈大。

代價有兩個。編譯器約多 7 kB（官方數字）；`new Function` 等同 `eval`，嚴格的內容安全政策（CSP）會禁止它，這時 Zod 會退回沒有編譯的版本。前端的回應通常幾百筆，省下的時間不到一毫秒，沒有必要。後端每秒處理大量請求時才值得考慮。CSP 在 [Ch 41](./41-frontend-security.md)。

### Standard Schema

Zod、Valibot、ArkType 各有自己的 API，表單與路由套件若要一一支援會很累。[Standard Schema](https://standardschema.dev/) 是一份共同介面：schema 物件上有一個 `~standard` 屬性，裡面的 `validate` 收 `unknown`，回傳值或問題清單。它的核心和我們的 `Schema<T>` 是同一個形狀。選套件時看它有沒有支援，之後要換比較容易。

### 把知識再多留一點

`time` 檢查過 `HH:mm`，型別卻還是 `string`，這份知識又丟了。讓 `refine` 回傳 [Ch 6](./06-structural-typing.md) 的品牌型別，後面的函式就能要求「一定是檢查過的時間」。Zod 的 `.brand()` 做的就是這件事。欄位多、規則重要的領域值得做；排程板的時間都從同一道門進來，本課沒有加。

## 動手練習

1. **補上 `oneOf`**。即時事件 `LiveEvent` 的 `type` 是三個字串之一，迷你庫還描述不了。寫一個 `oneOf("created", "updated", "deleted")`，並讓推導出來的型別和 `LiveEvent` 完全相同。

   <details>
   <summary>參考解答</summary>

   ```ts
   export const oneOf = <const T extends string>(...allowed: T[]): Schema<T> => (v, path = "") => {
     const hit = allowed.find((a) => a === v);
     return hit === undefined ? { ok: false, issues: [{ path, message: `要 ${allowed.join("、")} 其中之一` }] } : { ok: true, data: hit };
   };
   ```

   回傳 `hit` 而不是 `v`，型別就是 `T`，不必斷言。完整版與型別測試在 `ch10/exercise.ts`。後端某天新增 `"moved"` 時，這個 schema 會拒絕它；想一想，即時更新收到不認得的事件，該報錯還是忽略？

   </details>

2. **安全地讀草稿**。寫 `readDraft(text: string | null)`，輸入是 `localStorage` 讀出來的字串，草稿有 `room` 與 `title`。至少處理四種情況：沒有、不是 JSON、欄位改過名、內容是 `null`。

   <details>
   <summary>參考解答</summary>

   ```ts
   export function readDraft(text: string | null): Draft | null {
     if (text === null) return null;
     try {
       const r = draft(JSON.parse(text));
       return r.ok ? r.data : null;
     } catch { return null; } // 不是 JSON，和格式不對一樣處理：當作沒有草稿
   }
   ```

   四種壞情況都當作沒有草稿，因為草稿遺失的代價低，不值得打斷使用者。換成付款資料，答案就不同。

   </details>

3. **替自己的專案找門**。搜尋 `.json()`、`JSON.parse`、`localStorage`、`sessionStorage`、`URLSearchParams`、`onmessage`、`import.meta.env`。每一處寫下：進來之後第一個用到它的地方在哪？中間有沒有檢查？先補「壞了會整頁空白」的那幾處。

## 本章重點整理

- 型別描述期待，不檢查資料；`any` 會讓未檢查的資料安靜地穿過邊界。
- 在門口用 `unknown` 接住，用 schema 檢查，型別由 schema 推導，兩者就不會各走各的。
- 解析交出一份新的、只含檢查過欄位的資料；驗證只回答是或不是。
- 一筆壞掉時要退回、丟掉還是修補，是產品決定；丟掉就要讓人知道。
- 錯誤回應也是外來資料，HTML 格式的 502 很常見。

## 自我檢核

- [ ] 能說出排程板的 `null` 從哪裡進來、在哪裡爆開、該在哪裡擋
- [ ] 不看範例，寫出 `Schema<T>` 的型別與 `nullable`
- [ ] 能向同事解釋「parse, don't validate」，並舉一個驗證過卻仍然出錯的例子
- [ ] 能替一份清單和一張帳單各選一種壞資料的處理方式，並說明為什麼不同
- [ ] 看到「症狀消失了」時，知道要再問哪一個問題

## 延伸閱讀

- **[Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)** — Alexis King（2019-11-05）
  - **讀哪裡**：從開頭讀到「The danger of validation」結束，後面是 Haskell 的實務細節
  - **學到什麼**：為什麼查過就忘的檢查會散落各處，以及型別怎麼把知識留下來
  - **前提知識**：範例是 Haskell；把 `Maybe` 想成「有值或沒有」就讀得下去
- **[Zod：Basic usage](https://zod.dev/basics)**
  - **讀哪裡**：整頁，約五分鐘
  - **學到什麼**：`parse`、`safeParse`、`validate` 的差別，以及輸入輸出型別不同時怎麼推導
  - **前提知識**：本章的迷你庫
- **[Zod Mini](https://zod.dev/packages/mini)**
  - **讀哪裡**：「Tree-shaking」與「When (not) to use Zod Mini」
  - **學到什麼**：官方自己反對過早在意體積的理由，和本章的數字對照著看
  - **前提知識**：無
- **[Window: postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage)** — MDN
  - **讀哪裡**：「Security concerns」
  - **學到什麼**：為什麼要同時檢查來源與格式
  - **前提知識**：知道網頁可以用 `<iframe>` 嵌入別的頁面

門口的檢查有了，型別的承諾才算數。還剩一個前提沒談：`tsc` 本身有沒有認真檢查。同一份程式，設定檔差幾行，可以是零個錯誤，也可以是一整頁。

→ [Ch 11 — tsconfig 與型別檢查的位置](./11-tsconfig.md)
