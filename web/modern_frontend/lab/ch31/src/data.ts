// 兩端都會用到的型別與工具。這個檔案同時在伺服器和瀏覽器執行，不能碰 document 或資料庫。
import type { Booking, Room } from "../../shared/domain.ts";

export type Board = { date: string; rooms: Room[]; bookings: Booking[] };
export type Usage = { room: string; percent: number }[];

/** JSON 放進 <script> 之前，把 < 換成 JSON 看得懂的跳脫寫法，字串裡的 </script> 就關不掉標籤。 */
export const safeJson = (value: unknown): string => JSON.stringify(value).replaceAll("<", "\\u003c");

/** 時區寫死成辦公室的日期，兩端才會算出同一個字串。 */
export const formatDate = (date: string): string =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
