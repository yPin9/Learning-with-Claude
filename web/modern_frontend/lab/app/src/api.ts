import type { ApiError, Booking, BookingDraft, Room } from "../../shared/domain.ts";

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
export const getBookings = (date: string, signal?: AbortSignal) => request<Booking[]>(`/api/bookings?date=${date}`, { signal: signal ?? null });
export const createBooking = (draft: BookingDraft, headers: Record<string, string> = {}) =>
  request<Booking>("/api/bookings", { method: "POST", body: JSON.stringify(draft), headers });
export const cancelBooking = (id: number) => request<Booking>(`/api/bookings/${id}`, { method: "DELETE" });
