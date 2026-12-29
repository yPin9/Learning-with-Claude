// 訂房表單（Ch 21）沿用「成功拿資料、失敗接例外」的寫法。這裡轉一手，送出的路只留一條。
import type { ApiError, Booking, BookingDraft } from "../../shared/domain.ts";
import { createClient, type Failure } from "./client.ts";

export const api = createClient();
/** 收到了明確的拒絕。沒收到、看不懂，都不算拒絕，因為不知道後端做了沒有。 */
export type Refusal = Exclude<Failure, { code: "NETWORK" | "BAD_RESPONSE" }>;
export const refused = (e: Failure): e is Refusal => e.code !== "NETWORK" && e.code !== "BAD_RESPONSE";

export class RequestFailed extends Error {
  readonly body: ApiError;
  constructor(body: ApiError) { super(body.code); this.body = body; }
}
export async function createBooking(body: BookingDraft, headers: Record<string, string> = {}): Promise<Booking> {
  const r = await api("POST /api/bookings", { body, headers });
  if (r.ok) return r.data;
  throw refused(r.error) ? new RequestFailed(r.error) : new Error(r.error.code);
}
