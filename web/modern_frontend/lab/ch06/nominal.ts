// 真的需要「同形狀、不同意思」時，讓形狀變得不一樣。
class RoomCode {
  readonly #value: string;
  constructor(value: string) { this.#value = value; }
  toString(): string { return this.#value; }
}
class PersonCode {
  readonly #value: string;
  constructor(value: string) { this.#value = value; }
  toString(): string { return this.#value; }
}
const swapped: PersonCode = new RoomCode("tokyo"); // 錯 TS2322
console.log(String(swapped));

declare const tag: unique symbol;
type RoomId = string & { readonly [tag]: "RoomId" };
type PersonId = string & { readonly [tag]: "PersonId" };
const roomId = (v: string): RoomId => {
  if (!/^[a-z]+$/.test(v)) throw new Error(`不是會議室代號：${v}`);
  return v as RoomId; // 安全：上一行剛檢查過格式，整個專案只在這裡斷言
};
const cancelAll = (owner: PersonId): string => `取消 ${owner} 的全部預約`;
cancelAll(roomId("tokyo")); // 錯 TS2345
cancelAll("yijun"); // 錯 TS2345
