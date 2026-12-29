// 對照用：四個 context 都拆了，state 卻還放在同一個 Provider。打字時整個函式重跑，data 又是一個新物件。
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { getRooms } from "./api.ts";
import { useBookings } from "./useBookings.ts";
import { useDate } from "./useDate.ts";
import { useLive } from "./useLive.ts";

export type Selection = { room: string; start: string } | null;
type Data = { me: string; date: string; setDate: (d: string) => void; rooms: Room[]; bookings: Booking[]; reload: () => void };
type Search = { query: string; setQuery: (q: string) => void };
type Select = (s: Selection) => void;
const DataContext = createContext<Data | undefined>(undefined);
const SearchContext = createContext<Search | undefined>(undefined);
const SelectionContext = createContext<Selection | undefined>(undefined);
const SelectContext = createContext<Select | undefined>(undefined);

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
  return (
    <DataContext value={{ me: "yijun", date, setDate, rooms, bookings, reload }}>
      <SearchContext value={{ query, setQuery }}>
        <SelectContext value={setSelection}>
          <SelectionContext value={selection}>{children}</SelectionContext>
        </SelectContext>
      </SearchContext>
    </DataContext>
  );
}

function need<T>(value: T | undefined): T {
  if (value === undefined) throw new Error("要放在 <BoardProvider> 裡面");
  return value;
}
export const useData = () => need(useContext(DataContext));
export const useSearch = () => need(useContext(SearchContext));
export const useSelection = () => need(useContext(SelectionContext));
export const useSelect = () => need(useContext(SelectContext));
export const useBoard = () => ({ ...useData(), ...useSearch(), selection: useSelection(), setSelection: useSelect() });
