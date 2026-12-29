// 調整時段的規則。沒有匯入 React，也沒有碰 DOM：拖曳和對話框都走這裡，才不會各錯各的。
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking } from "../../shared/domain.ts";
import { moveBooking, RequestFailed, type Place } from "./api.ts";
import { explain } from "./errors.ts";

export type { Place };
export const same = (a: Place, b: Place) => a.room === b.room && a.start === b.start && a.end === b.end;
export const show = (p: Place) => `${p.start}–${p.end}`;

/** 搬到 room，前後移動幾格。長度不變；拖出開放時間就貼著邊。 */
export function shift(from: Place, room: string, slots: number): Place {
  const length = toMinutes(from.end) - toMinutes(from.start);
  const start = Math.min(Math.max(toMinutes(from.start) + slots * SLOT, OPEN), CLOSE - length);
  return { room, start: toTime(start), end: toTime(start + length) };
}

export type Saved =
  | { is: "saved"; booking: Booking }
  | { is: "clash"; theirs: Booking }
  | { is: "refused"; text: string }
  | { is: "unsure" }; // 沒收到看得懂的回應：不知道後端做了沒有

/** base 是使用者開始調整時看到的那一份，不是清單裡最新的那一份。 */
export async function save(base: Booking, mine: Place): Promise<Saved> {
  try {
    return { is: "saved", booking: await moveBooking(base, mine) };
  } catch (e) {
    if (!(e instanceof RequestFailed) || e.status >= 500) return { is: "unsure" };
    const { code, current } = e.body;
    if (code === "E-4120" && current) {
      if (same(current, mine)) return { is: "saved", booking: current }; // 上次其實改到了，只是回應弄丟
      if (same(current, base)) return save(current, mine); // 對方改的是主旨，時段沒有人動過
      return { is: "clash", theirs: current };
    }
    if (code === "E-4040") return { is: "refused", text: "這筆預約已經被取消了，沒有東西可以改。" };
    if (code === "E-4030") return { is: "refused", text: "這筆預約是別人訂的，要請訂的人來改。" };
    return { is: "refused", text: explain(e.body, { title: base.title, date: base.date, ...mine }).text };
  }
}
