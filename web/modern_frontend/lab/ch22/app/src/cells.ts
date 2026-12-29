// 一列有哪些格子：空的時段一格一格，預約合併成一格。純函式，沒有匯入 React 也沒有碰 DOM。
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking } from "../../shared/domain.ts";

/** bookings 是空的代表可以預約。end 不含。 */
export type Cell = { start: string; end: string; bookings: Booking[] };

export function toCells(bookings: Booking[]): Cell[] {
  const cells: Cell[] = [], rest = bookings.toSorted((a, b) => toMinutes(a.start) - toMinutes(b.start));
  for (let t = OPEN; t < CLOSE; ) {
    const cell: Booking[] = [];
    let end = t + SLOT;
    // 不在半小時格線上的預約會撐大它碰到的格子；兩筆碰到同一格就放在一起，不能讓任何一筆消失。
    while (rest[0] && toMinutes(rest[0].start) < end) {
      const b = rest.shift()!; // 上一行剛確認過有
      cell.push(b);
      end = Math.max(end, t + Math.ceil((toMinutes(b.end) - t) / SLOT) * SLOT);
    }
    cells.push({ start: toTime(t), end: toTime(end), bookings: cell });
    t = end;
  }
  return cells;
}
export const covers = (cell: { start: string; end: string }, time: string) => cell.start <= time && time < cell.end; // HH:mm 補滿兩位，字串順序就是時間順序
/** 第幾欄（從 1 起算，第 1 欄是會議室名稱）。 */
export const column = (time: string) => (toMinutes(time) - OPEN) / SLOT + 2;
