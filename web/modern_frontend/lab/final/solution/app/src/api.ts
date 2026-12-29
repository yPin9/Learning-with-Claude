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

const PATIENCE = 10_000; // 超過就當成沒收到。讀和寫都要有，否則畫面會永遠停在「送出中」
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const limit = AbortSignal.timeout(PATIENCE);
  const res = await fetch(path, { ...init, signal: init.signal ? AbortSignal.any([init.signal, limit]) : limit, headers: { "content-type": "application/json", ...init.headers } });
  const body = await res.json(); // 閘道回一頁 HTML 時在這裡丟例外，呼叫的人會當成「沒收到」
  if (!res.ok) throw new RequestFailed(res.status, body as ApiError);
  return body as T;
}

export const getRooms = (signal: AbortSignal) => request<Room[]>("/api/rooms", { signal });

function isBooking(v: unknown): v is Booking {
  if (typeof v !== "object" || v === null) return false;
  const b = v as Record<string, unknown>; // 剛確認過是物件，欄位逐一檢查
  return typeof b.id === "number" && ["room", "title", "date", "owner"].every((k) => typeof b[k] === "string")
    && typeof b.start === "string" && typeof b.end === "string" && toMinutes(b.start) < toMinutes(b.end)
    && (b.bookedFor === null || typeof b.bookedFor === "string") && typeof b.version === "number";
}
export type Day = { rows: Booking[]; unreadable: number };
/** 看不懂的那幾筆不畫，但要說出少了幾筆：那個時段看起來是空的，其實不是。 */
export async function getBookings(date: string, signal: AbortSignal): Promise<Day> {
  const all = await request<unknown>(`/api/bookings?date=${date}`, { signal });
  if (!Array.isArray(all)) throw new TypeError("預約清單的格式不對");
  const rows = all.filter(isBooking);
  return { rows, unreadable: all.length - rows.length };
}
export const createBooking = (draft: BookingDraft, headers: Record<string, string> = {}) =>
  request<Booking>("/api/bookings", { method: "POST", body: JSON.stringify(draft), headers });
export const cancelBooking = (id: number) => request<Booking>(`/api/bookings/${id}`, { method: "DELETE" });

/** 會議室和起訖時間是同一個決定，永遠一起送，不會拼出沒有人要的時段。 */
export type Place = Pick<Booking, "room" | "start" | "end">;
export const moveBooking = (base: Booking, { room, start, end }: Place) =>
  request<Booking>(`/api/bookings/${base.id}`, { method: "PATCH", body: JSON.stringify({ room, start, end }), headers: { "if-match": String(base.version) } });
