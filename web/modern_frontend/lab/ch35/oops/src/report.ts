import * as z from "zod";
import { CLOSE, OPEN, toMinutes, type Booking, type Room } from "../../shared/domain.ts";

export const TITLE = "會議室使用率"; // 三個月後，有人想在按鈕的提示文字裡重用它
const time = z.string().regex(/^\d{2}:\d{2}$/);
const Input = z.array(z.object({ room: z.string(), start: time, end: time }));

export function buildReport(rooms: Room[], bookings: Booking[]): string {
  const rows = Input.parse(bookings);
  const lines = rooms.map((r) => {
    const used = rows.filter((b) => b.room === r.id).reduce((sum, b) => sum + toMinutes(b.end) - toMinutes(b.start), 0);
    return `${r.name}\t${Math.round((used / (CLOSE - OPEN)) * 100)}%`;
  });
  return [TITLE, ...lines].join("\n");
}
