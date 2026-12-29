import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { getRooms } from "./api.ts";
import { useBookings } from "./useBookings.ts";
import { useDate } from "./useDate.ts";
import { useLive } from "./useLive.ts";

// 依「多常變」拆成三個 Context：資料很少變、選取偶爾變、搜尋每個按鍵都變。
export type Selection = { room: string; start: string } | null;
type Data = { me: string; date: string; setDate: (d: string) => void; rooms: Room[]; bookings: Booking[]; loading: boolean; reload: () => void };
type Search = { query: string; setQuery: (q: string) => void };
type Pick = { selection: Selection; setSelection: (s: Selection) => void };

const DataContext = createContext<Data | null>(null);
const SearchContext = createContext<Search | null>(null);
const PickContext = createContext<Pick | null>(null);

export function BoardProvider({ children }: { children: ReactNode }) {
  const [date, setDate] = useDate();
  const [rooms, setRooms] = useState<Room[]>([]);
  const [query, setQuery] = useState("");
  const [selection, setSelection] = useState<Selection>(null);
  const { bookings, loading, reload } = useBookings(date);
  useLive(date, reload);
  useEffect(() => {
    getRooms().then(setRooms);
  }, []);
  const data = useMemo(() => ({ me: "yijun", date, setDate, rooms, bookings, loading, reload }), [date, setDate, rooms, bookings, loading, reload]);
  const search = useMemo(() => ({ query, setQuery }), [query]);
  const pick = useMemo(() => ({ selection, setSelection }), [selection]);
  return (
    <DataContext value={data}>
      <SearchContext value={search}>
        <PickContext value={pick}>{children}</PickContext>
      </SearchContext>
    </DataContext>
  );
}

function need<T>(v: T | null): T {
  if (v === null) throw new Error("要放在 <BoardProvider> 裡面");
  return v;
}
export const useData = () => need(useContext(DataContext));
export const useSearch = () => need(useContext(SearchContext));
export const usePick = () => need(useContext(PickContext));
/** 三個都要的元件用這個；任何一個變了都會重新渲染。 */
export const useBoard = () => ({ ...useData(), ...useSearch(), ...usePick() });
