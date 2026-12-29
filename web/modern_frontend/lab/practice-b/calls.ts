// 型別測試。標了「要紅」的行必須報錯，其他行必須沒有錯。check.ts 會逐行核對。
import type { Equal, Expect } from "../ch08/equal.ts";
import type { Booking, Room } from "../shared/domain.ts";
import { createClient } from "CLIENT";

const client = createClient();
const draft = { room: "tokyo", title: "面談", date: "2026-12-03", start: "09:00", end: "10:00" };

export async function good(): Promise<void> {
  const rooms = await client("GET /api/rooms");
  const day = await client("GET /api/bookings", { query: { date: "2026-12-03" } });
  const made = await client("POST /api/bookings", { body: draft });
  const moved = await client("PATCH /api/bookings/:id", { params: { id: 7 }, body: { start: "09:30" } });
  await client("DELETE /api/bookings/:id", { params: { id: "7" } });
  if (rooms.ok) { type _ = Expect<Equal<typeof rooms.data, Room[]>>; }
  if (day.ok) { type _ = Expect<Equal<typeof day.data, Booking[]>>; }
  if (made.ok) { type _ = Expect<Equal<typeof made.data, Booking>>; }
  if (!moved.ok && moved.error.code === "E-4090") { type _ = Expect<Equal<typeof moved.error.conflict, { start: string; end: string }>>; }
}
export async function bad(): Promise<void> {
  await client("GET /api/room"); // 要紅：路徑拼錯
  await client("PATCH /api/bookings/:id", { body: { start: "09:30" } }); // 要紅：少了 params
  await client("DELETE /api/bookings/:id", { params: { bookingId: 7 } }); // 要紅：參數名稱不對
  await client("PATCH /api/bookings/:id", { params: { id: 7 }, body: { start: 930 } }); // 要紅：body 的型別不對
  await client("POST /api/bookings", { body: { room: "tokyo", title: "面談" } }); // 要紅：body 少了必填欄位
  const day = await client("GET /api/bookings", { query: { date: "2026-12-03" } });
  void day.data; // 要紅：還沒檢查 ok 就讀資料
}
