// 名字不重要，形狀才算數。
import type { Room } from "../shared/domain.ts";

type Seat = { name: string; capacity: number };
const describe = (s: Seat): string => `${s.name} 可以坐 ${s.capacity} 人`;

const tokyo: Room = { id: "tokyo", name: "Tokyo", capacity: 12, equipment: ["投影機"] };
console.log(describe(tokyo)); // Room 沒有宣告自己是 Seat，照樣可以傳

class Taxi { name = "計程車"; capacity = 4; }
console.log(describe(new Taxi())); // 連 class 也一樣：只看它有哪些欄位

const phoneBooth = { name: "電話亭" };
describe(phoneBooth); // 錯 TS2741

// 形狀只說「至少有這些」，所以讀鍵名時 TypeScript 不敢保證沒有別的。
for (const key of Object.keys(tokyo)) {
  //         ^?
  console.log(tokyo[key]); // 錯 TS7053
}

// 同樣的形狀可以互相替代，這也表示「意思不同、形狀相同」的東西擋不住。
type RoomId = string;
type PersonId = string;
const cancelAll = (owner: PersonId): string => `取消 ${owner} 的全部預約`;
const room: RoomId = "tokyo";
console.log(cancelAll(room)); // 會議室代號被當成人，沒有錯誤
