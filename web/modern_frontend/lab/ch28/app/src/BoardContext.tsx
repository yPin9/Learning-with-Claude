// 依「多常變、誰在讀」拆成四個 context。每個 Provider 只管自己的 state，內容用 children 傳入：
// 搜尋字串變了，只有 SearchProvider 重跑，外層的 DataProvider 不會產生新的 value 物件，所以不必用 useMemo。
import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useState, type ReactNode } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { allRooms, client } from "./queries.ts";
import { useBookings } from "./useBookings.ts";
import { useDate } from "./useDate.ts";
import { useLive } from "./useLive.ts";

export type Selection = { room: string; start: string } | null;
type Data = { me: string; date: string; setDate: (d: string) => void; rooms: Room[]; bookings: Booking[]; loading: boolean; failed: boolean; reload: () => void };
type Search = { query: string; setQuery: (q: string) => void };
type Select = (s: Selection) => void;

const DataContext = createContext<Data | undefined>(undefined);
const SearchContext = createContext<Search | undefined>(undefined);
const SelectionContext = createContext<Selection | undefined>(undefined); // null 是「沒有選」，undefined 才是「沒有 Provider」
const SelectContext = createContext<Select | undefined>(undefined);

const NONE: Room[] = [];
function DataProvider({ children }: { children: ReactNode }) {
  const [date, setDate] = useDate();
  const { data: rooms = NONE } = useQuery(allRooms, client);
  const { bookings, loading, failed, reload } = useBookings(date);
  useLive(date, reload);
  return <DataContext value={{ me: "yijun", date, setDate, rooms, bookings, loading, failed, reload }}>{children}</DataContext>;
}

function SearchProvider({ children }: { children: ReactNode }) {
  const [query, setQuery] = useState("");
  return <SearchContext value={{ query, setQuery }}>{children}</SearchContext>;
}

function SelectionProvider({ children }: { children: ReactNode }) {
  const [selection, setSelection] = useState<Selection>(null);
  return (
    <SelectContext value={setSelection}>
      <SelectionContext value={selection}>{children}</SelectionContext>
    </SelectContext>
  );
}

export function BoardProvider({ children }: { children: ReactNode }) {
  return (
    <DataProvider>
      <SearchProvider>
        <SelectionProvider>{children}</SelectionProvider>
      </SearchProvider>
    </DataProvider>
  );
}

function need<T>(value: T | undefined): T {
  if (value === undefined) throw new Error("要放在 <BoardProvider> 裡面");
  return value;
}
export const useData = () => need(useContext(DataContext));
export const useSearch = () => need(useContext(SearchContext));
export const useSelection = () => need(useContext(SelectionContext));
/** 只要「改選取」的函式。它從頭到尾是同一個，讀它的元件不會因為選取改變而重跑。 */
export const useSelect = () => need(useContext(SelectContext));
/** 全部都要。任何一個變了都會重跑，只給數量少的元件用（表單、標題列）。 */
export const useBoard = () => ({ ...useData(), ...useSearch(), selection: useSelection(), setSelection: useSelect() });
