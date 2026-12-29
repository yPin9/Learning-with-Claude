import { toMinutes, type ApiError, type Booking, type BookingDraft, type Room } from "../../shared/domain.ts";

export class RequestFailed extends Error {
  readonly status: number;
  readonly body: ApiError;
  constructor(status: number, body: ApiError) {
    super(body.code);
    this.status = status;
    this.body = body;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, { ...init, headers: { "content-type": "application/json", ...init.headers } });
  const body = await res.json();
  if (!res.ok) throw new RequestFailed(res.status, body as ApiError);
  return body as T;
}

export const getRooms = (signal?: AbortSignal) => request<Room[]>("/api/rooms", { signal: signal ?? null });

function isBooking(v: unknown): v is Booking {
  if (typeof v !== "object" || v === null) return false;
  const b = v as Record<string, unknown>;
  return typeof b.id === "number" && ["room", "title", "date", "owner"].every((k) => typeof b[k] === "string")
    && typeof b.start === "string" && typeof b.end === "string" && toMinutes(b.start) < toMinutes(b.end)
    && (b.bookedFor === null || typeof b.bookedFor === "string") && typeof b.version === "number";
}
// 一筆壞掉不該賠上整天的畫面：留下看得懂的，壞的記錄下來。
export async function getBookings(date: string, signal?: AbortSignal): Promise<Booking[]> {
  const rows = await request<unknown>(`/api/bookings?date=${date}`, { signal: signal ?? null });
  if (!Array.isArray(rows)) throw new TypeError("預約清單的格式不對");
  const good = rows.filter(isBooking);
  if (good.length < rows.length) console.warn(`略過 ${rows.length - good.length} 筆格式不對的預約`);
  return good;
}
export const createBooking = (draft: BookingDraft, headers: Record<string, string> = {}) =>
  request<Booking>("/api/bookings", { method: "POST", body: JSON.stringify(draft), headers });
export const cancelBooking = (id: number) => request<Booking>(`/api/bookings/${id}`, { method: "DELETE" });
