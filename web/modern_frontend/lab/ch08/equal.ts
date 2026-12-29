// 型別測試：兩個型別完全相同才編得過。原理在 Ch 9。
export type Equal<A, B> = (<T>() => T extends A ? 1 : 2) extends (<T>() => T extends B ? 1 : 2) ? true : false;
export type Expect<T extends true> = T;
