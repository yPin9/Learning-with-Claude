// 瀏覽器內建的拖放。一個頁面同時只會拖一樣東西，所以放在模組裡，拖的過程不必重畫任何元件。
import type { DragEvent } from "react";
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking } from "../../shared/domain.ts";

let held: { booking: Booking; grabbed: number } | null = null; // grabbed：抓在這筆預約的第幾格

/** 指標在這一列的第幾格。用第一格的位置和寬度算，指在預約上面也算得出來。 */
function cellOf(e: DragEvent): { room: string; cell: number } | null {
  const row = (e.target as HTMLElement).closest<HTMLElement>("[data-room]"), first = row?.querySelector("[data-start]")?.getBoundingClientRect(); // 拖放事件只會從元素發出
  if (!row?.dataset.room || !first) return null;
  return { room: row.dataset.room, cell: Math.floor((e.clientX - first.left) / first.width) };
}
export function lift(e: DragEvent, booking: Booking): void {
  const at = cellOf(e);
  if (!at) return e.preventDefault();
  e.dataTransfer.effectAllowed = "move";
  e.dataTransfer.setData("text/plain", ""); // 有些瀏覽器沒有資料就不開始拖。主旨不放進去，免得被拖到別的程式
  held = { booking, grabbed: at.cell - (toMinutes(booking.start) - OPEN) / SLOT };
}
export const allow = (e: DragEvent): void => { if (held) e.preventDefault(); };
export const release = (): void => { held = null; };
export function land(e: DragEvent): { booking: Booking; room: string; start: string; end: string } | null {
  const at = cellOf(e), from = held;
  held = null;
  if (!at || !from) return null;
  e.preventDefault();
  const { booking, grabbed } = from, length = toMinutes(booking.end) - toMinutes(booking.start);
  const start = Math.min(Math.max(OPEN + (at.cell - grabbed) * SLOT, OPEN), CLOSE - length);
  return { booking, room: at.room, start: toTime(start), end: toTime(start + length) };
}
