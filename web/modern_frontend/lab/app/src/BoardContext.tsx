import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { getRooms } from "./api.ts";
import { useBookings } from "./useBookings.ts";
import { useDate } from "./useDate.ts";
import { useLive } from "./useLive.ts";

export type Selection = { room: string; start: string } | null;
type BoardState = {
  me: string;
  date: string;
  setDate: (d: string) => void;
  rooms: Room[];
  bookings: Booking[];
  reload: () => void;
  query: string;
  setQuery: (q: string) => void;
  selection: Selection;
  setSelection: (s: Selection) => void;
};

const Context = createContext<BoardState | null>(null);

export function BoardProvider({ children }: { children: ReactNode }) {
  const [date, setDate] = useDate();
  const [rooms, setRooms] = useState<Room[]>([]);
  const [query, setQuery] = useState("");
  const [selection, setSelection] = useState<Selection>(null);
  const { bookings, reload } = useBookings(date);
  useLive(date, reload);
  useEffect(() => {
    getRooms().then(setRooms);
  }, []);
  return <Context value={{ me: "yijun", date, setDate, rooms, bookings, reload, query, setQuery, selection, setSelection }}>{children}</Context>;
}

export function useBoard(): BoardState {
  const v = useContext(Context);
  if (!v) throw new Error("useBoard 要放在 <BoardProvider> 裡面");
  return v;
}
