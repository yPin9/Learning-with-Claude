// 訂房規則：R1 不重疊（半開區間）、R2 結束晚於開始、R3 08:00–20:00、P1 最長 4 小時。
// R4（只有預約人能改、能取消）在 api.ts 檢查，因為它需要知道「誰在操作」。
import { CLOSE, OPEN, toMinutes, type ApiError, type Booking, type Room } from "../shared/domain.ts";
import { NOW } from "./data.ts";

export type Rejection = { status: number; body: ApiError };
type Unchecked = Partial<Record<"room" | "title" | "date" | "start" | "end", unknown>>;

export function validate(b: Unchecked, rooms: Room[], bookings: Booking[], ignoreId?: number): Rejection | null {
  const bad = (field: string, rule: string): Rejection => ({ status: 400, body: { code: "E-4012", field, rule } });
  const { room, title, date, start, end } = b;
  if (!rooms.some((r) => r.id === room)) return bad("room", "room");
  if (typeof title !== "string" || !title.trim()) return bad("title", "required");
  if (typeof date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(date) || Number.isNaN(Date.parse(date))) return bad("date", "format");
  const time = /^([01]\d|2[0-3]):[0-5]\d$/;
  if (typeof start !== "string" || !time.test(start)) return bad("start", "format");
  if (typeof end !== "string" || !time.test(end)) return bad("end", "format");
  if (`${date}T${start}` < NOW) return bad("start", "past");
  const [s, e] = [toMinutes(start), toMinutes(end)];
  if (e <= s) return bad("end", "R2");
  if (s < OPEN || e > CLOSE) return bad("start", "R3");
  if (e - s > 240) return bad("end", "P1");
  const hit = bookings.find((x) => x.id !== ignoreId && x.room === room && x.date === date && s < toMinutes(x.end) && toMinutes(x.start) < e);
  return hit ? { status: 409, body: { code: "E-4090", rule: "R1", conflict: { start: hit.start, end: hit.end } } } : null;
}
