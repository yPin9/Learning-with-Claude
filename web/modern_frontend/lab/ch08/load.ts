// 從 Ch 7 的 BoardState 出發：把會變的部分變成參數。
import type { Booking, Room } from "../shared/domain.ts";
import type { Equal, Expect } from "./equal.ts";

export type Load<T, E = { code: string }> =
  | { status: "loading" }
  | { status: "ready"; data: T }
  | { status: "refreshing"; data: T }
  | { status: "failed"; error: E };

export function dataOr<T>(s: Load<T>, fallback: T): T {
  return s.status === "ready" || s.status === "refreshing" ? s.data : fallback;
}

const bookings = dataOr({ status: "loading" } as Load<Booking[]>, []);
//    ^?
const usage = dataOr({ status: "ready", data: 0.62 } as Load<number>, 0);
//    ^?
type T1 = Expect<Equal<typeof bookings, Booking[]>>;
type T2 = Expect<Equal<typeof usage, string>>; // 錯 TS2344

// 對照：三種寫法收同樣的東西，回來的型別不同。
const firstAny = (list: any[]): any => list[0];
const firstUnknown = (list: unknown[]): unknown => list[0];
const first = <T>(list: T[]): T | undefined => list[0];
declare const rooms: Room[];
export function compare(): void {
  const a = firstAny(rooms);
  //    ^?
  const b = firstUnknown(rooms);
  //    ^?
  const c = first(rooms);
  //    ^?
  a.capcity.toFixed(); // 拼錯，沒有人說
  b.capacity; // 錯 TS18046
  c?.capcity; // 錯 TS2551
}
export type { T1, T2 };
