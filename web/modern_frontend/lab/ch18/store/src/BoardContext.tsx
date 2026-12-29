// store 版：資料仍走 context；搜尋與選取住在 store。context 只負責「把 store 遞下去」，它的 value 從頭到尾是同一個。
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { getRooms } from "./api.ts";
import { createStore, useStore, type Store } from "./store.ts";
import { useBookings } from "./useBookings.ts";
import { useDate } from "./useDate.ts";
import { useLive } from "./useLive.ts";

export type Selection = { room: string; start: string } | null;
type Data = { me: string; date: string; setDate: (d: string) => void; rooms: Room[]; bookings: Booking[]; reload: () => void };
type Ui = { query: string; selection: Selection };
const DataContext = createContext<Data | undefined>(undefined);
const UiContext = createContext<Store<Ui> | undefined>(undefined);

export function BoardProvider({ children }: { children: ReactNode }) {
  const [ui] = useState(() => createStore<Ui>({ query: "", selection: null })); // 每個 Provider 一份，不放在模組最外層
  const [date, setDate] = useDate();
  const [rooms, setRooms] = useState<Room[]>([]);
  const { bookings, reload } = useBookings(date);
  useLive(date, reload);
  useEffect(() => {
    getRooms().then(setRooms);
  }, []);
  return (
    <UiContext value={ui}>
      <DataContext value={{ me: "yijun", date, setDate, rooms, bookings, reload }}>{children}</DataContext>
    </UiContext>
  );
}

function need<T>(value: T | undefined): T {
  if (value === undefined) throw new Error("要放在 <BoardProvider> 裡面");
  return value;
}
export const useData = () => need(useContext(DataContext));
export const useUi = <S,>(selector: (ui: Ui) => S): S => useStore(need(useContext(UiContext)), selector);
export const useSetUi = () => need(useContext(UiContext)).set;
export function useBoard() {
  const set = useSetUi();
  return {
    ...useData(), query: useUi((s) => s.query), selection: useUi((s) => s.selection),
    setQuery: (query: string) => set({ query }), setSelection: (selection: Selection) => set({ selection }),
  };
}
