// 同一個變數，在不同行有不同的型別。
import type { Booking } from "../shared/domain.ts";

export function when(value: string | Date | null): string {
  const before = value;
  //    ^?
  if (value === null) return "沒有時間";
  const afterNull = value;
  //    ^?
  if (typeof value === "string") {
    const inside = value;
    //    ^?
    return inside.slice(0, 5);
  }
  const rest = value;
  //    ^?
  void before; void afterNull;
  return rest.toISOString().slice(11, 16);
}

type Conflict = { code: "E-4090"; conflict: { start: string; end: string } };
type FieldError = { code: "E-4012"; field: string };
export function explain(e: Conflict | FieldError | Error): string {
  if (e instanceof Error) return e.message;
  if ("conflict" in e) return `${e.conflict.start} 到 ${e.conflict.end} 已經有人訂了`;
  const left = e;
  //    ^?
  return `欄位 ${left.field} 有問題`;
}

// 真假值判斷會把 0 和空字串也丟掉。
export function spare(count: number | undefined): string {
  if (count) return `還剩 ${count} 間`;
  const falsy = count;
  //    ^?
  return falsy === undefined ? "不知道剩幾間" : "沒有了";
}

// 沒有縮小就直接用。
export const title = (b: Booking | undefined): string => b.title; // 錯 TS18048
export const len = (v: unknown): number => (typeof v === "object" ? Object.keys(v).length : 0); // 錯 TS2769
