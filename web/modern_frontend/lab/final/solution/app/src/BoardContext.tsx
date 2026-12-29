// 依「多常變、誰在讀」拆成四個 context，結構和 Ch 18 相同；多了「不知道」的幾種狀態。
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { Room } from "../../shared/domain.ts";
import { getRooms } from "./api.ts";
import { useBookings, type Bookings } from "./useBookings.ts";
import { useDate } from "./useDate.ts";
import { useLive } from "./useLive.ts";

export type Selection = { room: string; start: string } | null;
type Data = Bookings & { me: string; date: string; setDate: (d: string) => void; rooms: Room[] };
type Search = { query: string; setQuery: (q: string) => void };
type Select = (s: Selection) => void;

const DataContext = createContext<Data | undefined>(undefined);
const SearchContext = createContext<Search | undefined>(undefined);
const SelectionContext = createContext<Selection | undefined>(undefined); // null 是「沒有選」，undefined 才是「沒有 Provider」
const SelectContext = createContext<Select | undefined>(undefined);

const NONE: Room[] = [];
/** 會議室清單。failed 只在一次都沒拿到時才是 true。 */
function useRooms() {
  const [rooms, setRooms] = useState<Room[] | "failed" | null>(null);
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    const mine = new AbortController();
    getRooms(mine.signal).then(setRooms, () => { if (!mine.signal.aborted) setRooms((now) => (Array.isArray(now) ? now : "failed")); });
    return () => mine.abort();
  }, [turn]);
  const again = useCallback(() => setTurn((n) => n + 1), []);
  return { rooms: Array.isArray(rooms) ? rooms : NONE, failed: rooms === "failed", again };
}

function DataProvider({ children }: { children: ReactNode }) {
  const [date, setDate] = useDate();
  const { rooms, failed, again } = useRooms();
  const day = useBookings(date);
  const reload = () => { day.reload(); if (failed) again(); };
  useLive(date, reload);
  return <DataContext value={{ ...day, me: "yijun", date, setDate, rooms, failed: failed || day.failed, reload }}>{children}</DataContext>;
}
function SearchProvider({ children }: { children: ReactNode }) {
  const [query, setQuery] = useState("");
  return <SearchContext value={{ query, setQuery }}>{children}</SearchContext>;
}
function SelectionProvider({ children }: { children: ReactNode }) {
  const [selection, setSelection] = useState<Selection>(null);
  return <SelectContext value={setSelection}><SelectionContext value={selection}>{children}</SelectionContext></SelectContext>;
}
export function BoardProvider({ children }: { children: ReactNode }) {
  return <DataProvider><SearchProvider><SelectionProvider>{children}</SelectionProvider></SearchProvider></DataProvider>;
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
