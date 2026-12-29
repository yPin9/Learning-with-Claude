// 虛構資料。三種種子：normal（案例）、large（60 間，效能實驗用）、dirty（混進一筆壞資料，Ch 10、29 用）。
import { addDays, CLOSE, OPEN, SLOT, toTime, type Booking, type Room } from "../shared/domain.ts";

export const NOW = "2026-12-02T14:05";
export type Seed = "normal" | "large" | "dirty";

export const ROOMS: Room[] = [
  { id: "taipei", name: "Taipei", capacity: 6, equipment: ["螢幕"] },
  { id: "tokyo", name: "Tokyo", capacity: 12, equipment: ["視訊設備", "白板"] },
  { id: "seoul", name: "Seoul", capacity: 4, equipment: [] },
];

const BOOKINGS: Omit<Booking, "version">[] = [
  { id: 1, room: "taipei", title: "週會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "yijun", bookedFor: null },
  { id: 2, room: "tokyo", title: "客戶簡報", date: "2026-12-03", start: "14:00", end: "16:00", owner: "yijun", bookedFor: "Kevin" },
  { id: 3, room: "taipei", title: "設計評審", date: "2026-12-04", start: "14:00", end: "15:30", owner: "yijun", bookedFor: "淑芬" },
  { id: 4, room: "seoul", title: "一對一", date: "2026-12-04", start: "09:00", end: "09:30", owner: "azhe", bookedFor: null },
  { id: 5, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "16:00", owner: "zhiming", bookedFor: null },
  { id: 6, room: "taipei", title: "供應商來訪", date: "2026-12-02", start: "16:30", end: "18:00", owner: "yijun", bookedFor: "淑芬" },
];

function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function large(): { rooms: Room[]; bookings: Booking[] } {
  const rnd = random(20261202);
  const rooms = Array.from({ length: 60 }, (_, i): Room => ({
    id: `r${i + 1}`, name: `Room ${String(i + 1).padStart(2, "0")}`, capacity: 2 + Math.floor(rnd() * 14), equipment: rnd() < 0.5 ? ["螢幕"] : [],
  }));
  const bookings: Booking[] = [];
  for (let d = 0; d < 5; d++) for (const r of rooms) {
    let t = OPEN + SLOT * Math.floor(rnd() * 4);
    while (t < CLOSE - 60) {
      const len = SLOT * (1 + Math.floor(rnd() * 4));
      if (t + len > CLOSE) break;
      bookings.push({ id: bookings.length + 1, room: r.id, title: `會議 ${bookings.length + 1}`, date: addDays("2026-12-02", d), start: toTime(t), end: toTime(t + len), owner: rnd() < 0.2 ? "yijun" : "azhe", bookedFor: null, version: 1 });
      t += len + SLOT * Math.floor(rnd() * 5);
    }
  }
  return { rooms, bookings };
}

export function seedData(kind: Seed): { rooms: Room[]; bookings: Booking[] } {
  if (kind === "large") return large();
  const bookings = BOOKINGS.map((b) => ({ ...b, version: 1 }));
  // 舊系統匯入時留下的一筆：start 是 null。型別說不可能，資料說可能，所以這裡要用斷言硬塞。
  if (kind === "dirty") bookings.push({ id: 7, room: "seoul", title: "匯入的舊資料", date: "2026-12-03", start: null as unknown as string, end: "12:00", owner: "azhe", bookedFor: null, version: 1 });
  return { rooms: structuredClone(ROOMS), bookings };
}
