import "server-only";
import { seedData } from "../server/data.ts";

export type User = { id: string; name: string; email: string; passwordHash: string; hrNote: string };
/** 全部虛構。CANARY 開頭的是「金絲雀」：任何送到瀏覽器的內容都不該出現它。 */
export const users: User[] = [
  { id: "yijun", name: "怡君", email: "yijun@example.com", passwordHash: "CANARY-HASH-1", hrNote: "CANARY-HR-1 試用期延長" },
  { id: "azhe", name: "阿哲", email: "azhe@example.com", passwordHash: "CANARY-HASH-2", hrNote: "CANARY-HR-2" },
];
let { bookings } = seedData("normal");
Object.assign(globalThis, { __reset: () => { ({ bookings } = seedData("normal")); } }); // 實驗用：每次攻擊前還原資料
export const all = () => bookings;
export const find = (id: number) => bookings.find((b) => b.id === id);
export const remove = (id: number) => { bookings = bookings.filter((b) => b.id !== id); };
export const rename = (id: number, title: string) => { bookings = bookings.map((b) => (b.id === id ? { ...b, title } : b)); };
