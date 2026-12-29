export type Room = { name: string };
export const label = (r: Room): string => `會議室 ${r.name}`;
console.log("（room.ts 被執行了）");
