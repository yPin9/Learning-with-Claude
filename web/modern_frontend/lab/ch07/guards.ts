// 把檢查抽成函式之後，編譯器還記得嗎？
import type { Booking } from "../shared/domain.ts";

const found: (Booking | undefined)[] = [];

const isReal = (b: Booking | undefined) => b !== undefined; // 沒寫回傳型別，編譯器自己推論出守衛
//    ^?
const isMine = (b: Booking | undefined) => b?.owner === "yijun"; // true 代表有；false 不代表沒有
//    ^?
const real = found.filter(isReal);
//    ^?
const mine = found.filter(isMine);
//    ^?

// 一加上 boolean 標註，推論就關掉了。
const isRealBool = (b: Booking | undefined): boolean => b !== undefined;
const lost = found.filter(isRealBool);
//    ^?

// 真假值：物件可以，數字不行，因為 0 也是假的。
const counts: (number | undefined)[] = [3, 0, undefined];
const kept = counts.filter((n) => !!n);
//    ^?
const right = counts.filter((n) => n !== undefined);
//    ^?

// 自己寫的守衛，編譯器照單全收，寫錯也一樣。
type Slot = { start: string; end: string };
export const isSlot = (v: unknown): v is Slot => typeof v === "object" && v !== null && "start" in v; // 漏了 end
const maybe: unknown = { start: "09:00" };
if (isSlot(maybe)) console.log(`結束時間：${maybe.end}`);

// 斷言函式：不成立就丟錯，成立的話後面每一行都算檢查過。
export function assertBooking(b: Booking | undefined, id: number): asserts b is Booking {
  if (b === undefined) throw new Error(`找不到預約 ${id}`);
}
const first = found[0];
try {
  assertBooking(first, 7);
  console.log(first.title);
} catch (e) {
  console.log((e as Error).message);
}
console.log(real.length, mine.length, lost.length, kept, right);
