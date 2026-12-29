# 練習 B — 型別安全的 API 用戶端

> **目標**：把 Ch 6–11 學到的東西拼起來，用一份路由表產生一個 API 用戶端：呼叫寫錯時編不過，回應不對時擋得住，失敗的種類分得開。完成後你驗證了「型別與執行期檢查可以只有一份源頭」。

> **環境**：`lab/`、TypeScript 7.1.2、Node 26.11、zod 4.6.7。檢查器會自己開假後端，不用瀏覽器，跑一次約兩秒。

## 背景與動機

排程板 v1 的 `api.ts` 有四個函式。產品接下來要加改時段、版本檢查、更多查詢條件，照目前的寫法，每加一個端點就要寫一次路徑、一次方法、一次型別、一次檢查，四處都可能對不上：

- 路徑改名，呼叫的地方沒改，上線後才收到 404。
- 後端多了一種錯誤碼，畫面統一顯示「失敗」（FE-08 的一半就是這樣來的）。
- 回應的形狀變了，[Ch 10](./10-runtime-validation.md) 補的檢查漏了這一條。

你要做的是阿哲準備放進正式專案的版本。阿哲的要求只有一句：**加一個端點，就是在表上加一行，其他地方都不用動。**

這類工具市面上有現成的（tRPC、ts-rest、從 OpenAPI 產生的用戶端）。自己做一次小的，之後評估它們時，你會知道該問什麼。

## 任務規格

寫一個 `client.ts`，匯出 `createClient({ baseUrl, fetch })`。`baseUrl` 接在路徑前面；`fetch` 可以換成假的，方便測試。它回傳一個函式：

```ts
const client = createClient({ baseUrl });
const r = await client("PATCH /api/bookings/:id", { params: { id: 7 }, body: { start: "09:30" } });
```

### 五個端點

| 端點 | 額外輸入 | 成功時的回應 |
|---|---|---|
| `GET /api/rooms` | 無 | `Room[]` |
| `GET /api/bookings` | `query: { date }` | `Booking[]` |
| `POST /api/bookings` | `body`：`room`、`title`、`date`、`start`、`end` 必填，`bookedFor` 選填 | `Booking` |
| `PATCH /api/bookings/:id` | `params: { id }`、`body`：上面五個必填欄位，全部變成選填 | `Booking` |
| `DELETE /api/bookings/:id` | `params: { id }` | `Booking` |

每個呼叫都可以另外帶 `headers`，例如 `{ "if-match": "1" }`。沒有必填輸入的端點可以省略第二個參數。

### 回傳值

可預期的失敗**不丟例外**，放在回傳值裡：

```ts
type Result<T> = { ok: true; data: T } | { ok: false; error: Failure };
```

`Failure` 是以 `code` 辨識的聯集，共八種：

| `code` | 附帶 | 意思 |
|---|---|---|
| `E-4000` | 無 | 請求格式壞掉 |
| `E-4012` | `field`、`rule` | 某個欄位不合規則 |
| `E-4030` | `rule` | 不是你的預約 |
| `E-4040` | 無 | 找不到 |
| `E-4090` | `rule`、`conflict: { start, end }` | 時段衝突 |
| `E-4120` | `current: Booking` | 版本過期 |
| `NETWORK` | 無 | 沒有收到回應 |
| `BAD_RESPONSE` | `status`、`where: string[]` | 收到了，但看不懂 |

### 必須做到

1. 路徑參數、`query`、`body`、`data` 的型別全部由路由表推導，不另外手寫。
2. 成功與失敗的回應都要在執行期檢查。形狀不對、不是 JSON、不認得的錯誤碼，都是 `BAD_RESPONSE`。
3. 路徑參數要編碼。`id` 是 `"1/2"` 時，不能變成兩段路徑。
4. 表上沒列的 `body` 欄位不會送出去。
5. 執行時少了路徑參數（有人用斷言繞過型別），丟例外，而且不能送出請求。

### 不可以用

- `any`、`@ts-ignore`、`@ts-expect-error`。
- 沒有說明理由的 `as`。需要的時候，在旁邊寫「哪一行證明這是對的」。
- 快取、重試、取消。它們屬於資料層，[練習 E](./practice-e-data-layer.md) 會做。

## 開始

```bash
cd web/modern_frontend/lab
cp -R practice-b/starter practice-b/my-client
node practice-b/check.ts practice-b/my-client
```

`my-` 開頭的目錄不會進版本庫。檢查器分兩部分：

- **型別**：把 `practice-b/calls.ts` 接到你的檔案，跑真的 `tsc`。裡面有 6 行標了「要紅」，每一行都必須報錯；其他行都不能報錯。
- **行為**：開假後端，實際呼叫 14 種情況，包括壞資料、502、斷線。

一開始大多是失敗，正常：

```text
失敗  該紅的有紅：路徑拼錯：沒有報錯
失敗  讀會議室：丟出例外：還沒寫：GET /api/rooms
3/23 通過
```

已經通過的三項是因為起點回傳 `unknown`，本來就不能直接讀 `data`，也沒有用 `any`。它們不代表你做了什麼。

`tsc` 直接跑時，會看到 `ch09/path.ts` 有四個錯，那是 [Ch 9](./09-conditional-mapped-types.md) 故意留下的示範，檢查器會忽略它們。

## 期望輸出範例

完成後，`practice-b/usage.ts` 這樣的程式應該能運作（它用的是有一筆壞資料的 `dirty` 種子）：

```ts
const clash = await client("POST /api/bookings", { body: draft });
console.log(clash.ok ? `訂到了 ${clash.data.id}` : explain(clash.error));
```

```text
這個時段和 10:00–11:00 重疊，換一個時間
訂到了 1000，版本 1
伺服器的回應看不懂（200）：2.start
```

`explain` 用 `switch (e.code)` 處理八種失敗，`default` 接 [Ch 7](./07-narrowing.md) 的 `assertNever`。之後多一種失敗，`tsc` 會指出這裡沒有處理。

邊界輸入：

```ts
await client("DELETE /api/bookings/:id", { params: { id: "1/2" } });
```

送出的網址以 `/api/bookings/1%2F2` 結尾，得到 `E-4040`。沒有編碼的話會變成 `/api/bookings/1/2`。這次兩者剛好都是 404，但在有巢狀路徑的 API 上，後者可能打到另一個端點。

## 如果你卡住了

1. **不知道從哪裡下手**：先寫路由表，用一個物件，鍵是 `"PATCH /api/bookings/:id"` 這種字串，值是那個端點的 schema。型別暫時不管，讓行為那一半先變綠。
2. **表的型別一下子變得很寬**：替變數標上 `Record<string, Route>`，每個鍵的細節就不見了。[Ch 6](./06-structural-typing.md) 的 `satisfies` 可以檢查形狀，又保留細節。
3. **推不出路徑參數**：`ch09/path.ts` 的 `Params` 找的是冒號後面的名字，想一想前面多一段 `PATCH ` 會不會影響它。執行期要拆開方法與路徑，用 `split(" ")` 就夠了。
4. **有的端點要 `body`，有的沒有**：不要想成一個大型別加很多條件。替 `params`、`query`、`body` 各算一小塊，沒有就給 `unknown`，再用 `&` 接起來。`X & unknown` 就是 `X`。
5. **第二個參數有時可省略**：參數清單本身可以是型別。`...args: [options?: O]` 和 `...args: [options: O]` 分別是可省略與必填，用條件型別選一個。下面有一個小例子。
6. **函式裡面一直報型別錯**：`key` 在函式裡還是型別參數，編譯器不知道它是哪一個端點。對外的簽名要精確，裡面可以先放寬成一個普通的型別再處理。

### 提示 4、5 的小例子：點飲料

咖啡要選大小，水不用。和 API 無關，手法相同：

```ts
type Menu = { espresso: { size: "S" | "L" }; water: object };
type Extra<K extends keyof Menu> = Menu[K] extends { size: infer S } ? { size: S } : unknown;
type Args<K extends keyof Menu> = keyof Extra<K> extends never ? [] : [options: Extra<K>];
declare function order<K extends keyof Menu>(item: K, ...args: Args<K>): void;

order("water");                    // 可以
order("espresso", { size: "L" });  // 可以
order("espresso");                 // TS2554: Expected 2 arguments, but got 1.
order("water", { size: "L" });     // TS2554: Expected 1 arguments, but got 2.
```

三個型別的分工：`Menu` 是源頭，`Extra` 算出這一項多要什麼，`Args` 決定參數有幾個。你的版本把 `Menu` 換成路由表，`Extra` 換成三塊相加。

## 實作步驟建議

### Step 1：路由表與最小的請求

寫五個端點的 schema 和路由表。`createClient` 先做到：拆開方法與路徑、送出請求、回傳 `{ ok: true, data }`。簽名維持鬆的。

輸出：「讀會議室」變綠。

### Step 2：路徑、查詢與 body

用 `replace` 換掉 `:id`，記得編碼；少了參數就丟例外。`query` 交給 `URLSearchParams`。`body` 先經過 schema 再轉成 JSON，沒列的欄位會被丟掉。

輸出：「查詢參數有送出去」「新增、修改、刪除同一筆」「參數有編碼」「表上沒列的欄位不會送出去」「繞過型別、少給參數」變綠。

### Step 3：失敗分類

先列出所有可能停在半路的地方：連不上、不是 JSON、狀態碼不是 2xx、是 2xx 但形狀不對。每一個對應到 `Failure` 的一種。`E-` 開頭的六種適合用 `z.discriminatedUnion("code", …)`。

輸出：行為那一半全綠。

### Step 4：把型別收緊

依序做，每一步跑一次檢查器：

1. `key` 的型別改成路由表的鍵（「路徑拼錯」變綠）。
2. 回傳型別從路由表的 `response` 推導（「推論結果」變綠）。
3. `params`、`query`、`body` 各算一塊再接起來（剩下四個「該紅」變綠）。

### Step 5：檢查你的斷言

搜尋自己檔案裡的 `as`。參考解答剩一個。每多一個，就問一次「哪一行執行過的程式證明它是對的」。

最後做阿哲的驗收：在表上加一行 `"GET /api/now"`，回應是 `{ now: string }`，呼叫看看，應該拿到 `2026-12-02T14:05`。需要改第二個地方嗎？

### Step 6（選做）：放回排程板

v1 的畫面用的是「成功拿資料、失敗接例外」。一次改完所有呼叫端風險太大，可以先寫一層轉接：

```ts
async function orThrow<T>(pending: Promise<Result<T>>): Promise<T> {
  const r = await pending;
  if (r.ok) return r.data;
  throw new RequestFailed(r.error);
}
const getRooms = () => orThrow(client("GET /api/rooms"));
```

```text
會議室 3 間
舊的接法照樣收到 E-4030
```

舊畫面照常運作，新畫面直接用 `Result`，逐一替換，最後刪掉轉接層。完整版在 `practice-b/adapter.ts`。轉接層要有拆除的時間點：`catch` 拿到的是 `unknown`，錯誤種類的窮舉檢查在這一層就斷了。

## 從變紅的項目反推原因

`practice-b/diagnose.ts` 模擬四種常見的寫法，看各會讓哪幾項變紅。對照自己的結果，通常比盯著程式找得快：

| 寫法 | 變紅的項目 | 為什麼 |
|---|---|---|
| 路由表標成 `Record<string, Route>` | 「路徑拼錯」沒有報錯、正確的呼叫反而報 TS2353 | 鍵變成任何字串，每個端點的細節都不見了 |
| `body` 直接 `JSON.stringify` | 「表上沒列的欄位不會送出去」 | 型別擋不住變數上多帶的屬性 |
| 直接 `await res.json()` | 「502 回 HTML」得到 `NETWORK` | 解析失敗也是例外，被包住 `fetch` 的 `catch` 一起接走 |
| 忘記接上 `query` | 「查詢參數有送出去」 | 後端沒收到日期就回傳全部，狀態碼仍是 200 |

第三種最容易留在正式環境：畫面叫使用者檢查網路，實際上是閘道掛了。讀取回應和解析 JSON 要分成兩步，才分得出是哪一種。

第四種連錯誤都沒有。後端把缺少的條件當成「不限」，前端拿到更多資料，型別完全正確。這類問題型別和 schema 都抓不到，要靠檢查結果的測試。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作</summary>

檔案在 `lab/practice-b/solution/client.ts`，約九十行。

```ts
// 型別安全的 API 用戶端：路由表是唯一的源頭，型別與執行期檢查都從它來。
import * as z from "zod";
import type { Params } from "../../ch09/path.ts";

// ── 1. 資料的形狀 ──────────────────────────────────────────
const time = z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/);
const room = z.object({ id: z.string(), name: z.string(), capacity: z.number(), equipment: z.array(z.string()) });
const booking = z.object({
  id: z.number(), room: z.string(), title: z.string(), date: z.string(), start: time, end: time,
  owner: z.string(), bookedFor: z.string().nullable(), version: z.number(),
});
const slot = z.object({ room: z.string(), title: z.string(), date: z.string(), start: z.string(), end: z.string() });

// ── 2. 路由表：加一個端點就是加一行 ─────────────────────────
const routes = {
  "GET /api/rooms": { response: z.array(room) },
  "GET /api/bookings": { query: z.object({ date: z.string() }), response: z.array(booking) },
  "POST /api/bookings": { body: slot.extend({ bookedFor: z.string().nullable().optional() }), response: booking },
  "PATCH /api/bookings/:id": { body: slot.partial(), response: booking }, // 後端會忽略 bookedFor，所以不列
  "DELETE /api/bookings/:id": { response: booking },
} satisfies Record<`${Method} /${string}`, Route>;

type Method = "GET" | "POST" | "PATCH" | "DELETE";
type Route = { query?: z.ZodType<Record<string, string>>; body?: z.ZodType; response: z.ZodType };
type Routes = typeof routes;
export type RouteKey = keyof Routes;

// ── 3. 從路由表算出每個端點的參數與回傳 ───────────────────────
// Params 找的是冒號後面的名字，前面的「PATCH 」不影響它，不用先切掉。
type ParamsOf<K extends RouteKey> = { [N in keyof Params<K>]: string | number };
type Options<K extends RouteKey> =
  & (keyof ParamsOf<K> extends never ? unknown : { params: ParamsOf<K> })
  & (Routes[K] extends { query: infer Q extends z.ZodType } ? { query: z.input<Q> } : unknown)
  & (Routes[K] extends { body: infer B extends z.ZodType } ? { body: z.input<B> } : unknown)
  & { headers?: Record<string, string> };
// 沒有任何必填欄位時，整個 options 可以省略。開頭的 K extends RouteKey 是為了逐一分配：
// 路徑拼錯時 K 會退回「全部端點」，分開算才會報「路徑不對」，不是「少一個參數」。
type Args<K extends RouteKey> = K extends RouteKey ? (Record<never, never> extends Options<K> ? [options?: Options<K>] : [options: Options<K>]) : never;
export type Output<K extends RouteKey> = z.output<Routes[K]["response"]>;

// ── 4. 失敗的種類：一個欄位 code 就分得開 ─────────────────────
const apiError = z.discriminatedUnion("code", [
  z.object({ code: z.literal("E-4000") }),
  z.object({ code: z.literal("E-4012"), field: z.string(), rule: z.string() }),
  z.object({ code: z.literal("E-4030"), rule: z.string() }),
  z.object({ code: z.literal("E-4040") }),
  z.object({ code: z.literal("E-4090"), rule: z.string(), conflict: z.object({ start: z.string(), end: z.string() }) }),
  z.object({ code: z.literal("E-4120"), current: booking }),
]);
export type Failure =
  | z.output<typeof apiError>
  | { code: "NETWORK" } // 沒有收到回應
  | { code: "BAD_RESPONSE"; status: number; where: string[] }; // 收到了，看不懂
export type Result<T> = { ok: true; data: T } | { ok: false; error: Failure };

// ── 5. 執行期 ─────────────────────────────────────────────
export type ClientOptions = { baseUrl?: string; fetch?: typeof fetch };
type Loose = { params?: Record<string, string | number>; query?: unknown; body?: unknown; headers?: Record<string, string> };

export function createClient({ baseUrl = "", fetch: send = fetch }: ClientOptions = {}) {
  return async function client<K extends RouteKey>(key: K, ...args: Args<K>): Promise<Result<Output<K>>> {
    const route: Route = routes[key];
    const options: Loose = args[0] ?? {};
    const [method = "", pattern = ""] = key.split(" ");
    const path = pattern.replace(/:(\w+)/g, (_, name: string) => {
      const value = options.params?.[name];
      if (value === undefined) throw new Error(`${key} 少了參數 ${name}`); // 程式寫錯，不是可預期的失敗
      return encodeURIComponent(value);
    });
    const query = route.query ? `?${new URLSearchParams(route.query.parse(options.query))}` : "";
    const init: RequestInit = { method, headers: { "content-type": "application/json", ...options.headers } };
    if (route.body) init.body = JSON.stringify(route.body.parse(options.body)); // parse 會丟掉表上沒列的欄位

    let res: Response, text: string;
    try {
      res = await send(baseUrl + path + query, init);
      text = await res.text();
    } catch { return { ok: false, error: { code: "NETWORK" } }; }

    const unreadable = (where: string[]): Result<never> => ({ ok: false, error: { code: "BAD_RESPONSE", status: res.status, where } });
    let json: unknown;
    try { json = JSON.parse(text); } catch { return unreadable(["不是 JSON"]); }
    if (!res.ok) {
      const failure = apiError.safeParse(json);
      return failure.success ? { ok: false, error: failure.data } : unreadable(["錯誤格式不認得"]);
    }
    const parsed = route.response.safeParse(json);
    if (!parsed.success) return unreadable(parsed.error.issues.map((i) => i.path.join(".") || "最外層"));
    // routes[key].response 剛檢查過 json；key 還是型別參數，編譯器無法把兩者連起來，所以用斷言。
    return { ok: true, data: parsed.data as Output<K> };
  };
}
```

**解答說明**

**路由表用 `satisfies`，不用型別標註。** 標成 `Record<…, Route>` 之後，`routes["GET /api/rooms"].response` 只剩「某個 schema」，推不出 `Room[]`。`satisfies` 檢查每一行符合 `Route`，同時保留每個鍵自己的型別。左邊的 `` `${Method} /${string}` `` 順便擋掉忘記寫方法的鍵。

**`Options` 用四塊相加。** 每一塊各問一個問題：路徑有沒有參數？表上有沒有 `query`？有沒有 `body`？沒有就是 `unknown`，加上去沒有影響。這比一個巢狀的條件型別好讀，錯誤訊息也短。

**`Args` 開頭的 `K extends RouteKey` 看起來多餘。** 我第一版沒有它，六個該紅的呼叫都有紅，但路徑拼錯時得到的是這一句：

```text
error TS2554: Expected 2 arguments, but got 1.
```

看的人會去補第二個參數，愈補愈錯。原因是 `"GET /api/room"` 對不上任何鍵，`K` 退回「全部端點」，合起來算就變成一定要有第二個參數。加上那一段會觸發 Ch 9 的分配律，每個端點各算一次，其中有些可以省略，參數個數的檢查便通過，錯誤落在真正錯的地方（TS2345，並列出五個正確的鍵）。給別人用的型別，**錯在哪裡**要和**有沒有錯**一起測。

**失敗分成兩類處理。** 使用者會遇到的（衝突、斷線、後端壞掉）放進 `Result`，呼叫的人不處理就讀不到 `data`。程式寫錯的（少了參數、`body` 不符合表）直接丟例外，因為它不該在畫面上出現一句「請再試一次」，該讓開發者看到。

**不認得的錯誤碼不猜。** 後端新增 `E-4290` 時，舊版前端會得到 `BAD_RESPONSE` 和狀態碼，畫面能說「看不懂伺服器的回應」。如果直接斷言成 `Failure`，`switch` 會走到 `assertNever` 丟例外，整個畫面跟著壞。

**唯一的 `as`** 在成功的那一行。`route` 為了能在函式裡操作，已經放寬成 `Route`，和 `K` 的關聯斷了。上一行剛用同一個鍵的 schema 檢查過，所以是安全的。想消掉它得把整個函式改寫成更複雜的泛型，這裡不划算。

**送出前也用 schema 處理 `body`**，目的不是驗證使用者輸入。使用者輸入合不合規則由後端決定，否則同一套規則要維護兩份。這裡要的是丟掉多餘欄位：結構化型別允許變數帶著額外的屬性，表單物件裡的內部備註可能就這樣送了出去。

</details>

## 測試用例

| 輸入 | 預期輸出 | 說明 |
|---|---|---|
| `GET /api/rooms` | `ok: true`，3 筆 | 沒有第二個參數 |
| `GET /api/bookings`，`date` 為 12 月 3 日 | 2 筆 | 查詢參數沒送出去的話會是 6 筆 |
| 新增→把開始改成 09:30→刪除 | 三次都成功，修改後 `version` 是 2 | 用新增回來的 `id` 接下去 |
| Taipei 10:30–11:30 | `E-4090`，`conflict.start` 是 `10:00` | 和「週會」重疊 |
| 結束早於開始 | `E-4012`，`field` 是 `end` | |
| 刪除 4 號 | `E-4030` | 那是阿哲的預約 |
| `if-match` 給 `"0"` | `E-4120`，附目前的內容 | |
| `id` 是 `"1/2"` | `E-4040`，網址含 `1%2F2` | 沒編碼會失敗 |
| `body` 多了 `note` | 送出的內容沒有 `note` | |
| `dirty` 種子的 12 月 3 日 | `BAD_RESPONSE` | 有一筆 `start` 是 `null` |
| 502，內容是 HTML | `BAD_RESPONSE`，`status` 是 502 | |
| 400，`code` 是 `E-9999` | `BAD_RESPONSE` | 後端比前端新 |
| `fetch` 丟例外 | `NETWORK` | |
| `DELETE`，第二個參數是 `{}` | 丟例外，沒有送出請求 | 不能打到 `/api/bookings/:id` |

`dirty` 那一列選擇整批退回，和 Ch 10 修正版的「丟掉壞的那筆」不同。用戶端這一層只回報事實；要不要逐筆挽救，由知道這份清單用途的人決定。想支援的話，見延伸挑戰。

### 檢查器自己可靠嗎

全綠也可能是檢查器太鬆。`practice-b/teeth.ts` 把參考解答弄壞五種，每一種都必須變紅：

```text
不檢查回應，直接相信：1 項變紅
不檢查錯誤的格式：1 項變紅
參數沒有編碼：1 項變紅
options 的型別放寬：4 項變紅
回傳型別寫死成 any：3 項變紅
5 種壞法都抓得到
```

第一種值得注意。拿掉回應檢查之後，**23 項裡有 22 項照樣是綠的**，型別那一半全部通過，正常資料的行為也全部正確。只有餵了壞資料的那一項會變紅。如果測試裡沒有準備壞資料，你永遠不會知道檢查被拿掉了。

最後一種也有意思：回傳 `any` 時，「還沒檢查 `ok` 就讀資料」不再報錯，因為 `any` 讓所有要求都消失。型別測試一定要包含「該紅的有紅」，只測正確用法抓不到這種退化。

## 延伸挑戰（加分）

- **每個端點只列自己會有的錯誤**：`GET /api/rooms` 不可能回 `E-4090`，現在的型別卻要你處理。在路由表加一欄 `errors`，讓 `Failure` 跟著端點變窄。做完想一想：後端某天多回一種，誰會發現？
- **支援逐筆挽救**：替清單型的端點加一個選項，回傳 `{ data, skipped }`，`skipped` 是壞掉的筆數。型別要做到：沒開這個選項時，讀不到 `skipped`。
- **換掉 zod**：改用 `ch10/app/src/schema.ts` 的迷你庫，或 `zod/mini`，量一次 gzip 後的大小（參考 `ch10/size.ts`）。路由表的寫法要改多少？如果只改 schema 那一段，你的分層是好的。
- **比較現成的方案**：讀 [tRPC](https://trpc.io/docs/concepts) 的概念頁，寫下三點：它的源頭放在哪裡？要求後端用什麼語言？回應有沒有在執行期檢查？

## 自我檢核

- [ ] `node practice-b/check.ts practice-b/my-client` 顯示 23/23 通過
- [ ] 在表上加一個端點，只動了一個地方
- [ ] 能說出自己檔案裡每個 `as` 旁邊，是哪一行證明了它
- [ ] 能解釋為什麼斷線放進 `Result`，少了參數卻丟例外
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自的取捨
- [ ] 有人提議「我們都用 TypeScript，不用在執行期檢查」時，能用 `teeth.ts` 的第一種情況回答

型別告一段落。下一個 Part 換一個問題：資料到手了，畫面怎麼跟著變？我們從零寫一個小小的 React，先把一次渲染做出來。

→ [Ch 12 — 迷你 React（一）：元素與第一次渲染](./12-mini-react-elements.md)
