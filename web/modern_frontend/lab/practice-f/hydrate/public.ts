// 從資料庫的完整資料挑出可以公開的欄位。這個檔案兩端都會用到，不能碰 document 或資料庫。
import type { Input } from "../contract.ts";

export type PublicRoom = { id: string; name: string; capacity: number; equipment: string[]; directions: string; mapUrl: string | null; note: string; busy: string[] };
export type Listing = { today: string; rooms: PublicRoom[] };

/** 逐欄列出要給的，不用 {...room}：資料庫日後多一個欄位，不會自動跟著公開。 */
export function toPublic({ now, rooms, bookings }: Input): Listing {
  const today = now.slice(0, 10);
  return {
    today,
    rooms: rooms.map((r) => ({
      id: r.id, name: r.name, capacity: r.capacity, equipment: r.equipment, directions: r.directions, note: r.note,
      mapUrl: URL.parse(r.mapUrl)?.protocol === "https:" ? r.mapUrl : null, // javascript: 開頭的網址點了會執行
      busy: bookings.filter((b) => b.room === r.id && b.date === today).map((b) => `${b.start}–${b.end}`).sort(),
    })),
  };
}

/** 網址和輸入框都是外部輸入：只認 1 到 999，其他一律當成沒有篩選。 */
export function parsePeople(text: string | null): number | null {
  const n = /^\d{1,3}$/.test(text?.trim() ?? "") ? Number(text) : 0;
  return n > 0 ? n : null;
}
export const fits = (capacity: number, people: number | null): boolean => people === null || capacity >= people;
export const countText = (n: number): string => (n ? `符合的會議室：${n} 間` : "沒有坐得下的會議室，請減少人數");
/** 把篩選寫回網址，重新整理或分享都看到同一頁。 */
export function remember(people: number | null): void {
  const url = new URL(location.href);
  if (people === null) url.searchParams.delete("people"); else url.searchParams.set("people", String(people));
  history.replaceState(null, "", url);
}
