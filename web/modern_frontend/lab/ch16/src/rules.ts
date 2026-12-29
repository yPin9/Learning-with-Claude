// 訂會議室表單的規則，全部寫在一個純函式裡。沒有匯入 React。
import { toMinutes, toTime } from "../../shared/domain.ts";

export type Fields = { room: string; title: string; start: string; end: string };
export type Form = Fields & { status: { is: "editing" } | { is: "sending" } | { is: "done" } | { is: "failed"; code: string } };
export type Action =
  | { type: "picked"; room: string; start: string }
  | { type: "typed"; field: keyof Fields; value: string }
  | { type: "submitted" }
  | { type: "succeeded" }
  | { type: "failed"; code: string };

export const empty: Form = { room: "", title: "", start: "", end: "", status: { is: "editing" } };
const plus = (time: string, minutes: number) => toTime(toMinutes(time) + minutes);

export function reduce(form: Form, action: Action): Form {
  if (form.status.is === "sending" && action.type !== "succeeded" && action.type !== "failed") return form; // 送出中，內容不准變
  switch (action.type) {
    case "picked":
      return { ...form, room: action.room, start: action.start, end: plus(action.start, 60), status: { is: "editing" } };
    case "typed": {
      const next: Form = { ...form, [action.field]: action.value, status: { is: "editing" } };
      // 改開始時間時，會議長度不變
      if (action.field === "start" && form.start && form.end && action.value) next.end = plus(action.value, toMinutes(form.end) - toMinutes(form.start));
      return next;
    }
    case "submitted": return { ...form, status: { is: "sending" } };
    case "succeeded": return { ...form, title: "", status: { is: "done" } };
    case "failed": return { ...form, status: { is: "failed", code: action.code } };
  }
}
