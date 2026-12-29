// 7.1 起，分配之後的 T 不再等同原本的 T。
// 例子：把「從哪個狀態走到哪個狀態」算成字串。To 必須是狀態之一。
type Step<S extends string, To extends S> = `${S} 到 ${To}`;

// S 是聯集，會一個一個拆開；進到分支時，S 只剩其中一個狀態，To 不再保證屬於它。
type Into<S extends string, To extends S> = S extends To ? never : Step<S, To>; // 錯 TS2344

// 修法：Step 其實不需要「To 屬於 S」，把約束放鬆；「屬於」的檢查留在最外層。
type StepOk<From extends string, To extends string> = `${From} 到 ${To}`;
type IntoOk<S extends string, To extends S> = S extends To ? never : StepOk<S, To>;
type Status = "loading" | "ready" | "refreshing" | "failed";
type W1 = IntoOk<Status, "ready">;
//   ^?
type W2 = IntoOk<Status, "redy">; // 錯 TS2344

// 不是每個分支都會壞：S 變小時，鍵只會變多，所以 K 仍然屬於 keyof T。
type PickIfSaved<T, K extends keyof T> = T extends { id: number } ? Pick<T, K> : never;
type W3 = PickIfSaved<{ id: number; title: string } | { title: string }, "title">;
//   ^?
export type { Into, W1, W2, W3 };
