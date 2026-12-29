// 條件型別：型別層的三元運算子。
import type { Booking } from "../shared/domain.ts";
import type { Equal, Expect } from "../ch08/equal.ts";

type IsText<T> = T extends string ? "文字" : "其他";
type A1 = IsText<"tokyo">;
//   ^?
type A2 = IsText<number>;
//   ^?

// 聯集會被拆開，一個一個算，再合起來：分配律。
type Wrap<T> = T extends unknown ? T[] : never;
type B1 = Wrap<string | number>;
//   ^?
type WrapWhole<T> = [T] extends [unknown] ? T[] : never; // 兩邊包起來就不拆
type B2 = WrapWhole<string | number>;
//   ^?

// Exclude 就是靠分配律一個一個篩。
type MyExclude<T, U> = T extends U ? never : T;
type C1 = MyExclude<"loading" | "ready" | "failed", "loading">;
//   ^?

// 空集合拆開來是零個，所以一個都不算，結果還是空集合。
type IsNever<T> = T extends never ? true : false;
type D1 = IsNever<never>;
//   ^?
type IsNeverOk<T> = [T] extends [never] ? true : false;
type D2 = IsNeverOk<never>;
//   ^?
type E1 = IsText<any>; // any 兩邊都走
//   ^?

// infer：比對成功時，把某一塊取出來取名字。
type ItemOf<T> = T extends readonly (infer Item)[] ? Item : never;
type F1 = ItemOf<Booking[]>;
type MyReturnType<F> = F extends (...args: never[]) => infer R ? R : never;
type F2 = MyReturnType<(n: number) => string>;
//   ^?
type MyAwaited<T> = T extends Promise<infer V> ? MyAwaited<V> : T;
type F3 = MyAwaited<Promise<Promise<Booking[]>>>;

export type Tests = [
  Expect<Equal<F1, Booking>>,
  Expect<Equal<F3, Booking[]>>,
  Expect<Equal<MyReturnType<typeof fetch>, ReturnType<typeof fetch>>>,
  Expect<Equal<C1, Exclude<"loading" | "ready" | "failed", "loading">>>,
  Expect<Equal<MyAwaited<ReturnType<typeof fetch>>, Response>>,
  Expect<Equal<F3, Booking>>, // 錯 TS2344
];
export type { A1, A2, B1, B2, D1, D2, E1, F2 };
