import { useEffect, useState } from "react";
import type { Room } from "../../shared/domain.ts";

export function useVisibleRooms(rooms: Room[], query: string): Room[] {
  const [visible, setVisible] = useState<Room[]>(rooms);
  useEffect(() => {
    setVisible(rooms.filter((r) => r.name.toLowerCase().includes(query.trim().toLowerCase())));
  }, [rooms, query]);
  return visible;
}
