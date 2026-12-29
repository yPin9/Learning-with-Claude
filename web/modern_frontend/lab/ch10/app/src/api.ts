import { toMinutes, type ApiError, type Booking, type BookingDraft, type Room } from "../../shared/domain.ts";
import { array, nullable, number, object, optional, refine, string, unknown, type Issue, type Schema } from "./schema.ts";

const time = refine(string, (v) => /^([01]\d|2[0-3]):[0-5]\d$/.test(v), "要 HH:mm");
const booking: Schema<Booking> = refine(
  object({
    id: number, room: string, title: string, date: string, start: time, end: time,
    owner: string, bookedFor: nullable(string), version: number,
  }),
  (b) => toMinutes(b.start) < toMinutes(b.end), "結束要晚於開始",
);
const room: Schema<Room> = object({ id: string, name: string, capacity: number, equipment: array(string) });
const apiError: Schema<ApiError> = object({
  code: string, field: optional(string), rule: optional(string),
  conflict: optional(object({ start: string, end: string })), current: optional(booking),
});

export class RequestFailed extends Error {
  readonly status: number;
  readonly body: ApiError;
  constructor(status: number, body: ApiError) {
    super(body.code);
    this.status = status;
    this.body = body;
  }
}
/** 後端說成功，內容卻不是約定的樣子。訊息裡只放位置和型別，不放資料內容。 */
export class BadResponse extends Error {
  constructor(path: string, issues: Issue[]) {
    super(`${path} 的回應格式不對：${issues.slice(0, 3).map((i) => `${i.path || "最外層"} ${i.message}`).join("；")}`);
  }
}

async function request<T>(path: string, schema: Schema<T>, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, { ...init, headers: { "content-type": "application/json", ...init.headers } });
  // 閘道故障時可能收到 HTML，解析失敗也要保留狀態碼。
  const body: unknown = await res.json().catch((e: unknown) => { if (e instanceof SyntaxError) return undefined; throw e; });
  if (!res.ok) {
    const failure = apiError(body);
    throw new RequestFailed(res.status, failure.ok ? failure.data : { code: `HTTP ${res.status}` });
  }
  const r = schema(body);
  if (!r.ok) throw new BadResponse(path, r.issues);
  return r.data;
}

export const getRooms = (signal?: AbortSignal) => request("/api/rooms", array(room), { signal: signal ?? null });
/** 一筆壞掉不該賠上整天的畫面：留下看得懂的，壞的記下位置。 */
export async function getBookings(date: string, signal?: AbortSignal): Promise<Booking[]> {
  const rows = await request(`/api/bookings?date=${date}`, array(unknown), { signal: signal ?? null });
  const checked = rows.map((row, i) => booking(row, `[${i}]`));
  const issues = checked.flatMap((r) => (r.ok ? [] : r.issues));
  if (issues.length) console.warn(`${date} 有格式不對的預約，沒有顯示：${issues.map((i) => `${i.path} ${i.message}`).join("；")}`);
  return checked.flatMap((r) => (r.ok ? [r.data] : []));
}
export const createBooking = (draft: BookingDraft, headers: Record<string, string> = {}) =>
  request("/api/bookings", booking, { method: "POST", body: JSON.stringify(draft), headers });
export const cancelBooking = (id: number) => request(`/api/bookings/${id}`, booking, { method: "DELETE" });
