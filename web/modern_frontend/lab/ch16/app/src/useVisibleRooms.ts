import type { Room } from "../../shared/domain.ts";

/** 篩選結果算得出來，所以不存。名字保留 use 開頭，呼叫的地方不用改。 */
export function useVisibleRooms(rooms: Room[], query: string): Room[] {
  const wanted = query.trim().toLowerCase();
  return rooms.filter((r) => r.name.toLowerCase().includes(wanted));
}
