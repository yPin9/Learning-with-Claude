// 示範資料，play.ts 與檢查器共用。地圖網址是假的。
import { NOW, seedData } from "../server/data.ts";
import type { Input, RoomInfo } from "./contract.ts";

const EXTRA: Record<string, Pick<RoomInfo, "directions" | "mapUrl" | "note">> = {
  taipei: { directions: "出電梯右轉，走到底", mapUrl: "https://maps.example/taipei", note: "週五下午例行清潔，16:00 後不開放" },
  tokyo: { directions: "出電梯左轉第一間", mapUrl: "https://maps.example/tokyo", note: "" },
  seoul: { directions: "茶水間旁邊", mapUrl: "https://maps.example/seoul", note: "門把壞了，請用右側的門" },
};
export function demo(): Input {
  const { rooms, bookings } = seedData("normal");
  return { now: NOW, bookings, rooms: rooms.map((r) => ({ ...r, ...EXTRA[r.id]! })) }; // 三間都有對應的說明
}
