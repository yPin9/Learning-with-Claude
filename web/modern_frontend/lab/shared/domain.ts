// 前後端共用的型別與純函式。型別只描述「應該長這樣」，不保證網路送來的真的長這樣（見 Ch 10）。
export type RoomId = string;
export type Room = { id: RoomId; name: string; capacity: number; equipment: string[] };
export type Booking = {
  id: number;
  room: RoomId;
  title: string;
  date: string; // YYYY-MM-DD，辦公室當地日期
  start: string; // HH:mm
  end: string; // HH:mm，不含（半開區間）
  owner: string; // 按下送出的人
  bookedFor: string | null; // 代訂時，真正要開會的人
  version: number;
};
export type BookingDraft = Pick<Booking, "room" | "title" | "date" | "start" | "end"> & { bookedFor?: string | null };
export type ApiError = { code: string; field?: string; rule?: string; conflict?: { start: string; end: string }; current?: Booking };
export type LiveEvent = { type: "created" | "updated" | "deleted"; booking: Booking };

export const OPEN = 8 * 60; // 08:00
export const CLOSE = 20 * 60; // 20:00
export const SLOT = 30;
export const toMinutes = (t: string): number => {
  const [h = NaN, m = NaN] = t.split(":").map(Number);
  return h * 60 + m;
};
export const toTime = (n: number): string => `${String(Math.floor(n / 60)).padStart(2, "0")}:${String(n % 60).padStart(2, "0")}`;
export const addDays = (date: string, n: number): string => new Date(Date.parse(`${date}T00:00:00Z`) + n * 864e5).toISOString().slice(0, 10);
