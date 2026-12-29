// 依「多常變」拆開的 context，結構和 Ch 18 相同。一天的預約另外給一個 hook，讀它的元件才會跟著重跑。
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Room } from "../../shared/domain.ts";
import { refresh, show, useDay, useLive, useRooms, type Day } from "./data.ts";
import { useDate } from "./useDate.ts";

export type Selection = { room: string; start: string } | null;
type Data = { me: string; date: string; setDate: (d: string) => void; rooms: Room[]; lostAt: number | null; reload: () => void };
type Search = { query: string; setQuery: (q: string) => void };
type Pick = { selection: Selection; setSelection: (s: Selection) => void };

const DataContext = createContext<Data | null>(null);
const SearchContext = createContext<Search | null>(null);
const PickContext = createContext<Pick | null>(null);

function DataProvider({ children }: { children: ReactNode }) {
  const [date, move] = useDate(), rooms = useRooms(), lostAt = useLive();
  const setDate = (d: string) => { show(d); move(d); }; // 在事件裡就開始抓，不等渲染
  useEffect(() => show(date), [date]); // 上一頁、下一頁不經過 setDate
  return <DataContext value={{ me: "yijun", date, setDate, rooms, lostAt, reload: refresh }}>{children}</DataContext>;
}
function SearchProvider({ children }: { children: ReactNode }) {
  const [query, setQuery] = useState("");
  return <SearchContext value={{ query, setQuery }}>{children}</SearchContext>;
}
function PickProvider({ children }: { children: ReactNode }) {
  const [selection, setSelection] = useState<Selection>(null);
  return <PickContext value={{ selection, setSelection }}>{children}</PickContext>;
}
export function BoardProvider({ children }: { children: ReactNode }) {
  return <DataProvider><SearchProvider><PickProvider>{children}</PickProvider></SearchProvider></DataProvider>;
}

function need<T>(v: T | null): T {
  if (v === null) throw new Error("要放在 <BoardProvider> 裡面");
  return v;
}
export const useData = () => need(useContext(DataContext));
/** 畫面上這一天的預約。 */
export const useShownDay = (): Day => useDay(useData().date);
export const useSearch = () => need(useContext(SearchContext));
export const usePick = () => need(useContext(PickContext));
export const useBoard = () => ({ ...useData(), ...useSearch(), ...usePick() });
