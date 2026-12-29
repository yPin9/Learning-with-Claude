import type { Room } from "../../shared/domain.ts";

export function useVisibleRooms(rooms: Room[], query: string): Room[] {
  const q = query.trim().toLowerCase();
  return rooms.filter((r) => r.name.toLowerCase().includes(q));
}
