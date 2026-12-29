// 從路徑字串算出需要哪些參數。只做型別；真的組網址留給練習 B。
import type { Equal, Expect } from "../ch08/equal.ts";

type ParamNames<P extends string> =
  P extends `${string}:${infer Name}/${infer Rest}` ? Name | ParamNames<Rest>
  : P extends `${string}:${infer Name}` ? Name
  : never;
export type Params<P extends string> = { [N in ParamNames<P>]: string };

type R1 = Params<"/api/rooms">;
//   ^?
type R2 = Params<"/api/bookings/:id">;
//   ^?
type R3 = Params<"/api/rooms/:room/bookings/:id">;
//   ^?

declare function path<const P extends string>(pattern: P, params: Params<P>): string;
export const calls = () => {
  path("/api/bookings/:id", { id: "7" });
  path("/api/bookings/:id", { ids: "7" }); // 錯 TS2353
  path("/api/rooms/:room/bookings/:id", { room: "tokyo" }); // 錯 TS2741
};

// 兩個邊界：帶查詢字串，以及執行期才組出來的字串。
type R4 = Params<"/api/bookings/:id?date=x">;
//   ^?
const dynamic: string = `/api/bookings/${":id"}`;
type R5 = Params<typeof dynamic>;
//   ^?
export const silent = () => path(dynamic, {}); // 沒有錯誤：編譯器不知道裡面有 :id

// 補起來：先切掉查詢字串；不是字面值就拒絕。
type SafeParams<P extends string> = P extends `${infer Path}?${string}` ? Params<Path> : Params<P>;
type R6 = SafeParams<"/api/bookings/:id?date=x">;
//   ^?
declare function safePath<const P extends string>(pattern: string extends P ? never : P, params: SafeParams<P>): string;
export const loud = () => {
  safePath("/api/bookings/:id?date=x", { id: "7" });
  safePath(dynamic, {}); // 錯 TS2345
};

export type Tests = [
  Expect<Equal<R2, { id: string }>>,
  Expect<Equal<R3, { room: string; id: string }>>,
  Expect<Equal<R3, { id: string }>>, // 錯 TS2344
];
export type { R1, R4, R5, R6 };
