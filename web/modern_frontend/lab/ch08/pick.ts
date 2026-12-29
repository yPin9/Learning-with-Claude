// keyof 與索引存取：讓「欄位名稱」和「物件」有關係。
import type { Booking } from "../shared/domain.ts";
import type { Equal, Expect } from "./equal.ts";

const b: Booking = { id: 1, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "17:00", owner: "azhe", bookedFor: null, version: 3 };

export function get<T, K extends keyof T>(obj: T, key: K): T[K] {
  return obj[key];
}
const v = get(b, "version");
//    ^?
const who = get(b, "bookedFor");
//    ^?
get(b, "titel"); // 錯 TS2345

export function pick<T extends object, K extends keyof T>(obj: T, keys: readonly K[]): Pick<T, K> {
  return Object.fromEntries(keys.map((k) => [k, obj[k]])) as Pick<T, K>; // 安全：鍵全部來自 keys，值全部來自 obj
}
const draft = pick(b, ["room", "title", "start"]);
type D = Expect<Equal<typeof draft, Pick<Booking, "room" | "title" | "start">>>;
draft.end; // 錯 TS2339

export function groupBy<T, K extends string>(list: readonly T[], keyOf: (item: T) => K): Partial<Record<K, T[]>> {
  const out: Partial<Record<K, T[]>> = {};
  for (const item of list) (out[keyOf(item)] ??= []).push(item);
  return out;
}
const byPart = groupBy([b], (x) => (x.start < "12:00" ? "上午" : "下午"));
//    ^?
console.log(v, who, draft, byPart.上午, byPart.下午?.length);
pick<Booking>(b, ["id"]); // 錯 TS2558
export type { D };
