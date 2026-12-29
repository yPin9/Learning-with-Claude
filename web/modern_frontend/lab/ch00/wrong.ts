// 故意寫錯：capacity 是數字，這裡給了字串。
import type { Room } from "../shared/domain.ts";

const room: Room = { id: "osaka", name: "Osaka", capacity: "8", equipment: [] };
const withSpare = (n: number): number => n + 2;
console.log(`${room.name} 加兩張椅子可以坐`, withSpare(room.capacity), "人");
