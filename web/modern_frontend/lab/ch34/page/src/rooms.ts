import { label } from "./hours.ts";

export type Room = { name: string; free: number };

export const ROOMS: Room[] = [
  { name: "Taipei", free: 540 },
  { name: "Tokyo", free: 960 },
  { name: "Seoul", free: 480 },
];

export function find(name: string): Room {
  const room = ROOMS.find((r) => r.name === name);
  if (!room) throw new Error(`沒有「${name}」這間，最早的空檔是 ${label(ROOMS[2]!.free)}`);
  return room;
}
