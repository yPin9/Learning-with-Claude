// 每週只有行政用一次的報表。它用 zod 檢查輸入，於是每個人一打開首頁都要先下載 zod。
import * as z from "zod";
import { CLOSE, OPEN, toMinutes, type Booking, type Room } from "../../shared/domain.ts";

// zod 載入時會用 new Function 試探能不能產生程式碼，嚴格的 CSP 會把這次試探記成違規。關掉它，驗證結果不變。
z.config({ jitless: true });
const time = z.string().regex(/^\d{2}:\d{2}$/);
const Input = z.array(z.object({ room: z.string(), start: time, end: time }));

export function buildReport(rooms: Room[], bookings: Booking[]): string {
  const rows = Input.parse(bookings);
  const lines = rooms
    .map((r) => {
      const used = rows.filter((b) => b.room === r.id).reduce((sum, b) => sum + toMinutes(b.end) - toMinutes(b.start), 0);
      return `${r.name}\t${Math.round((used / (CLOSE - OPEN)) * 100)}%`;
    });
  return ["會議室使用率", ...lines].join("\n");
}
