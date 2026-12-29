// 型別是「值的集合」。
type Status = "loading" | "ready" | "failed";
const s1: Status = "ready"; // 1 個值的集合，放進 3 個值的集合
const wide: string = s1; // 3 個值的集合，放進所有字串
const back: Status = wide; // 錯 TS2322

type Named = { name: string };
type Sized = { capacity: number };
type Both = Named & Sized; // 交集：要求變多，符合的值變少
type Either = Named | Sized; // 聯集：要求變少，符合的值變多
const both: Both = { name: "Seoul", capacity: 4 };
const either: Either = both;
console.log(either.name); // 錯 TS2339
type OnlyShared = keyof Either;
//   ^?
type AllKeys = keyof Both;
//   ^?
type Impossible = string & number;
//   ^?

// unknown 是全部的值；never 是空集合；any 兩邊都不算。
const anything: unknown = JSON.parse('{"name":"Taipei"}');
console.log(anything.name); // 錯 TS18046
const noCheck: any = JSON.parse('{"name":"Taipei"}');
const n: number = noCheck.name; // any 讀出來還是 any，塞給 number 沒人抱怨
console.log(n);
const empty: never[] = [];
const rooms: Named[] = empty; // 空集合可以放進任何集合
console.log(rooms.length, back);
