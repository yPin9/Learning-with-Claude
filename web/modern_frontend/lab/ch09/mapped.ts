// 映射型別：型別層的迴圈，走過每一個鍵。
import type { Booking, LiveEvent } from "../shared/domain.ts";
import type { Equal, Expect } from "../ch08/equal.ts";

type MyPartial<T> = { [K in keyof T]?: T[K] };
type MyRequired<T> = { [K in keyof T]-?: T[K] };
type Mutable<T> = { -readonly [K in keyof T]: T[K] };
type MyPick<T, K extends keyof T> = { [P in K]: T[P] };
type MyRecord<K extends PropertyKey, V> = { [P in K]: V };

type Draft = { title: string; bookedFor?: string; readonly room: string };
type P1 = MyPartial<Draft>;
//   ^?
type P2 = MyRequired<Draft>;
//   ^?
type P3 = Mutable<Draft>;
//   ^?

// 表單的錯誤訊息：每個欄位都可能有一句話。欄位改名，這裡跟著改。
type FieldErrors<T> = { [K in keyof T]?: string };
const errors: FieldErrors<Pick<Booking, "title" | "start" | "end">> = { start: "結束要晚於開始" };
const typo: FieldErrors<Booking> = { strat: "結束要晚於開始" }; // 錯 TS2561

// 用 as 換鍵名，或丟掉某些鍵。
type Handlers = { [T in LiveEvent["type"] as `on${Capitalize<T>}`]: (b: Booking) => void };
//   ^?
type KeysOf<T, V> = { [K in keyof T as T[K] extends V ? K : never]: T[K] };
type Numbers = KeysOf<Booking, number>;
//   ^?

export type Tests = [
  Expect<Equal<MyPartial<Booking>, Partial<Booking>>>,
  Expect<Equal<MyRequired<Draft>, Required<Draft>>>,
  Expect<Equal<MyPick<Booking, "id" | "room">, Pick<Booking, "id" | "room">>>,
  Expect<Equal<MyRecord<"a" | "b", number>, Record<"a" | "b", number>>>,
  Expect<Equal<MyPartial<Draft>, Draft>>, // 錯 TS2344
];
console.log(errors, typo);
export type { P1, P2, P3, Handlers, Numbers };
