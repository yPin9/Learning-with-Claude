// 資料層。畫面只認得這裡匯出的東西；裡面怎麼做、要拆成幾個檔，由你決定。
// 現在的內容是「晴天版」：網路快、沒有別人、一切成功的時候才對。
import { useEffect, useState } from "react";
import type { ApiError, Booking, Room } from "../../shared/domain.ts";
import { cancelBooking, getBookings, getRooms } from "./api.ts";

/** 一天的資料現在是什麼狀況。「還不知道」和「整天空著」是不同的東西，所以不用空陣列代表讀取中。 */
export type Day =
  | { status: "loading" }
  | { status: "failed" } // 從來沒有拿到過
  | { status: "ready"; rows: Booking[]; unreadable: number; old: boolean }; // unreadable：看不懂的筆數。old：最近一次重抓失敗，內容可能過期
/** 取消之後要告訴使用者的事。一筆預約一則。 */
export type Notice = { booking: Booking } & ({ is: "canceled"; text?: string } | { is: "restoring" } | { is: "failed" | "taken"; text: string });
export type Fields = Pick<Booking, "room" | "title" | "date" | "start" | "end">;
export type Saved = { is: "saved" } | { is: "stale"; theirs: Booking } | { is: "refused"; error: ApiError } | { is: "unsure" }; // unsure：沒收到看得懂的回應

const loaders = new Set<() => void>();
/** 資料可能變了，重新問後端。 */
export const refresh = (): void => { for (const load of loaders) load(); };

export function useRooms(): Room[] {
  const [rooms, setRooms] = useState<Room[]>([]);
  useEffect(() => { void getRooms().then(setRooms); }, []);
  return rooms;
}

export function useDay(date: string): Day {
  const [loaded, setLoaded] = useState<{ date: string; rows: Booking[] } | null>(null);
  useEffect(() => {
    const load = () => { void getBookings(date).then((rows) => setLoaded({ date, rows })); };
    load();
    loaders.add(load);
    return () => { loaders.delete(load); };
  }, [date]);
  return loaded?.date === date ? { status: "ready", rows: loaded.rows, unreadable: 0, old: false } : { status: "loading" };
}

/** 開始收即時通知，整個 app 只呼叫一次。連著是 null；斷了就回傳從什麼時候開始斷（Date.now() 的毫秒）。 */
export function useLive(): number | null {
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.addEventListener("change", refresh);
    return () => source.close();
  }, []);
  return null;
}

export function useCancel(): { notices: Notice[]; cancel: (b: Booking) => void; undo: (b: Booking) => void } {
  return { notices: [], cancel: (b) => { void cancelBooking(b.id).then(refresh); }, undo: () => {} };
}

/** base：開始改的時候看到的那一份。mine：使用者想要的樣子。 */
export async function save(base: Booking, mine: Fields): Promise<Saved> {
  const res = await fetch(`/api/bookings/${base.id}`, { method: "PATCH", body: JSON.stringify(mine) });
  if (!res.ok) return { is: "refused", error: (await res.json()) as ApiError }; // 假設後端一定照約定回錯誤
  refresh();
  return { is: "saved" };
}

/** 使用者看過 theirs 之後，仍選擇「用我的修改」：要送出的內容是什麼？ */
export function rebase(_base: Booking, mine: Fields, _theirs: Booking): Fields {
  return mine;
}
