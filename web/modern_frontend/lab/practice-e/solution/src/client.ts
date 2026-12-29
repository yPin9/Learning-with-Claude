// 練習 B 的用戶端，改了三處：可以取消（signal）、清單回報看不懂幾筆、路徑參數的型別搬進來。
import * as z from "zod";

// ── 1. 資料的形狀 ──────────────────────────────────────────
const time = z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/);
const room = z.object({ id: z.string(), name: z.string(), capacity: z.number(), equipment: z.array(z.string()) });
const booking = z.object({
  id: z.number(), room: z.string(), title: z.string(), date: z.string(), start: time, end: time,
  owner: z.string(), bookedFor: z.string().nullable(), version: z.number(),
});
const slot = z.object({ room: z.string(), title: z.string(), date: z.string(), start: z.string(), end: z.string() });

/** 一筆壞掉不該賠上整天，也不能悄悄少一筆：留下看得懂的，並數出其餘有幾筆。 */
const day = z.array(z.unknown()).transform((all) => {
  const rows = all.flatMap((x) => { const r = booking.safeParse(x); return r.success ? [r.data] : []; });
  return { rows, unreadable: all.length - rows.length };
});

// ── 2. 路由表：加一個端點就是加一行 ─────────────────────────
const routes = {
  "GET /api/rooms": { response: z.array(room) },
  "GET /api/bookings": { query: z.object({ date: z.string() }), response: day },
  "POST /api/bookings": { body: slot.extend({ bookedFor: z.string().nullable().optional() }), response: booking },
  "PATCH /api/bookings/:id": { body: slot.partial(), response: booking }, // 後端會忽略 bookedFor，所以不列
  "DELETE /api/bookings/:id": { response: booking },
} satisfies Record<`${Method} /${string}`, Route>;

type Method = "GET" | "POST" | "PATCH" | "DELETE";
type Route = { query?: z.ZodType<Record<string, string>>; body?: z.ZodType; response: z.ZodType };
type Routes = typeof routes;
export type RouteKey = keyof Routes;

// ── 3. 從路由表算出每個端點的參數與回傳 ───────────────────────
type ParamNames<P extends string> = P extends `${string}:${infer Name}/${infer Rest}` ? Name | ParamNames<Rest> : P extends `${string}:${infer Name}` ? Name : never; // Ch 9
type ParamsOf<K extends RouteKey> = { [N in ParamNames<K>]: string | number };
type Options<K extends RouteKey> =
  & (keyof ParamsOf<K> extends never ? unknown : { params: ParamsOf<K> })
  & (Routes[K] extends { query: infer Q extends z.ZodType } ? { query: z.input<Q> } : unknown)
  & (Routes[K] extends { body: infer B extends z.ZodType } ? { body: z.input<B> } : unknown)
  & { headers?: Record<string, string>; signal?: AbortSignal };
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
type Loose = { params?: Record<string, string | number>; query?: unknown; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal };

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
    if (options.signal) init.signal = options.signal; // 取消之後一律得到 NETWORK；要不要理它，由知道自己取消過的人決定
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
