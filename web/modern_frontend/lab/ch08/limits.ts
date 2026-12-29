// 泛型函式的裡面，和「用錯泛型」的樣子。
import type { Room } from "../shared/domain.ts";

// 呼叫的人決定 T，寫函式的人不能替他決定。
export function rename<T extends { name: string }>(x: T, name: string): T {
  return { name }; // 錯 TS2322
}
export function renameOk<T extends { name: string }>(x: T, name: string): T {
  return { ...x, name };
}
const literal = renameOk({ name: "Tokyo", capacity: 12 } as const, "Osaka");
//    ^?
console.log(`型別說是 Tokyo，實際是 ${literal.name}`);

// 沒有約束，裡面什麼都不能假設。
export const area = <T>(x: T): number => x.capacity * 2; // 錯 TS2339

// 只出現一次的型別參數：沒有建立任何關係。
export const label1 = <T extends { name: string }>(x: T): string => x.name;
export const label2 = (x: { name: string }): string => x.name; // 一模一樣，少一個符號

// 只出現在回傳值：偽裝成泛型的 as。
const parse = <T>(text: string): T => JSON.parse(text) as T;
const rooms = parse<Room[]>('{"code":"E-5000"}');
//    ^?
try { console.log(rooms.map((r) => r.name)); } catch (e) { console.log((e as Error).message); }
