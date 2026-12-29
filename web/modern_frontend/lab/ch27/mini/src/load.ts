// 網址 → 這一頁要的資料。沒有匯入 React，也不知道是誰在呼叫它。
import { addDays, type Booking, type Room } from "../../shared/domain.ts";

export type Screen =
  | { page: "day"; path: string; date: string; rooms: Room[]; bookings: Booking[] }
  | { page: "room"; path: string; date: string; room: Room; bookings: Booking[] }
  | { page: "missing"; path: string }
  | { page: "broken"; path: string };

/** match("/rooms/:room", "/rooms/tokyo") → { room: "tokyo" }；對不上是 null。 */
export function match(pattern: string, path: string): Record<string, string> | null {
  const want = pattern.split("/"), got = path.split("/"), params: Record<string, string> = {};
  if (want.length !== got.length) return null;
  for (const [i, part] of want.entries()) {
    if (part.startsWith(":")) params[part.slice(1)] = decodeURIComponent(got[i]!); // 長度相同，一定有
    else if (part !== got[i]) return null;
  }
  return params;
}

export function dateFrom(url: URL): string {
  const d = url.searchParams.get("date") ?? "", ms = /^\d{4}-\d{2}-\d{2}$/.test(d) ? Date.parse(d) : NaN;
  return !Number.isNaN(ms) && new Date(ms).toISOString().slice(0, 10) === d ? d : "2026-12-02";
}
export const dayUrl = (date: string, n = 0) => `/?date=${addDays(date, n)}`;

async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const res = await fetch(path, { signal });
  if (!res.ok) throw new Error(`${path} 回應 ${res.status}`);
  return (await res.json()) as T; // 示範頁省略內容檢查，正式的寫法在 Ch 10
}
export const getRooms = (signal: AbortSignal) => get<Room[]>("/api/rooms", signal);
export const getDay = (date: string, signal: AbortSignal) => get<Booking[]>(`/api/bookings?date=${date}`, signal);

export async function load(url: URL, signal: AbortSignal): Promise<Screen> {
  const path = url.pathname, date = dateFrom(url), at = match("/rooms/:room", path);
  if (path !== "/" && !at) return { page: "missing", path };
  try {
    const [rooms, bookings] = await Promise.all([getRooms(signal), getDay(date, signal)]);
    if (!at) return { page: "day", path, date, rooms, bookings };
    const room = rooms.find((r) => r.id === at.room);
    return room ? { page: "room", path, date, room, bookings: bookings.filter((b) => b.room === room.id) } : { page: "missing", path };
  } catch (e) {
    if (signal.aborted) throw e; // 被取消不是失敗，交給呼叫的人忽略
    return { page: "broken", path };
  }
}
