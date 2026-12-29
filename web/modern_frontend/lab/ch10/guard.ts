// 手寫守衛：編譯器相信你的回傳型別，不核對你檢查了什麼。
import type { Equal, Expect } from "../ch08/equal.ts";
import type { Booking } from "../shared/domain.ts";
import { nullable, number, object, string, type Infer } from "./app/src/schema.ts";

export function isBookingLazy(v: unknown): v is Booking {
  return typeof v === "object" && v !== null && "id" in v; // 只看了 id，照樣編得過
}

// 由 schema 推導：漏寫一欄，型別就少一欄。
const booking = object({ id: number, room: string, title: string, date: string, start: string, end: string, owner: string, bookedFor: nullable(string), version: number });
const forgot = object({ id: number, room: string, title: string, date: string, end: string, owner: string, bookedFor: nullable(string), version: number });
type FromSchema = Infer<typeof booking>;
//   ^?
export type Tests = [
  Expect<Equal<FromSchema, Booking>>,
  Expect<Equal<Infer<typeof forgot>, Booking>>, // 錯 TS2344
];
export function use(input: unknown): Booking | undefined {
  const r = forgot(input);
  return r.ok ? r.data : undefined; // 錯 TS2741
}
if (import.meta.main) {
  const row: unknown = JSON.parse('{"id":7}');
  if (isBookingLazy(row)) {
    try { console.log(row.start.split(":")); } catch (e) { console.log(`守衛說是 Booking，下一行就壞：${(e as Error).message}`); }
  }
  const r = booking(row);
  console.log(`schema 說：${r.ok ? "通過" : `${r.issues.length} 個問題，第一個是 ${r.issues[0]?.path} ${r.issues[0]?.message}`}`);
}
