import type { Room } from "../../shared/domain.ts";

/** 和 Ch 16 的 useVisibleRooms 一字不差，只是名字不再以 use 開頭：它沒有呼叫任何 hook。 */
export function visibleRooms(rooms: Room[], query: string): Room[] {
  const wanted = query.trim().toLowerCase();
  return rooms.filter((r) => r.name.toLowerCase().includes(wanted));
}
