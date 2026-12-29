// 畫面上看得到的一切，都要能從這個物件算出來。檢查器會用這個形狀呼叫你的 render，不要改欄位。
import type { Booking, Room } from "../../shared/domain.ts";

export type State = {
  date: string; // YYYY-MM-DD
  query: string; // 搜尋框裡的字
  picked: { room: string; start: string } | null; // 選了哪一格
  rooms: Room[];
  bookings: Booking[]; // date 那一天的預約
  status: "loading" | "ready" | "failed";
};

export const initial: State = { date: "2026-12-02", query: "", picked: null, rooms: [], bookings: [], status: "loading" };
