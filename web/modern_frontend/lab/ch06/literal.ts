// 推論會猜你之後要不要改。
let method = "POST";
//  ^?
const fixed = "POST";
//    ^?
const request = { method: "POST", retries: 2 };
//    ^?
const frozen = { method: "POST", retries: 2 } as const;
//    ^?

type Method = "GET" | "POST" | "PATCH" | "DELETE";
const call = (m: Method): string => m;
call(fixed);
call(request.method); // 錯 TS2345
call(frozen.method);

// 標註、satisfies、as：三種把型別寫上去的方式。
type Rule = { message: string; field?: string };
const annotated: Record<string, Rule> = { R1: { message: "時段重疊" } };
const checked = { R1: { message: "時段重疊" }, R2: { message: "結束要晚於開始", field: "end" } } satisfies Record<string, Rule>;
const forced = { R1: { mesage: "時段重疊" } as unknown as Rule };
const a = annotated.R9;
//    ^?
const b = checked.R2.field;
//    ^?
checked.R9; // 錯 TS2339
const typo = { R1: { mesage: "時段重疊" } } satisfies Record<string, Rule>; // 錯 TS2561
console.log(method, a, b, forced.R1.message, typo); // forced.R1.message 是 undefined

// 不用 enum，也能有一份「執行期查得到、型別也認得」的清單。
export const ERROR_TEXT = { "E-4012": "欄位有誤", "E-4090": "時段被訂走了", "E-4030": "不是你的預約" } as const;
export type ErrorCode = keyof typeof ERROR_TEXT;
//          ^?
export const isErrorCode = (v: string): v is ErrorCode => Object.hasOwn(ERROR_TEXT, v);
