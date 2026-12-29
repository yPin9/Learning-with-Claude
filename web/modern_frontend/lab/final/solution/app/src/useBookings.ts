import { useCallback, useEffect, useRef, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { getBookings, type Day } from "./api.ts";

/** day 是 null 代表從來沒拿到過。date 和內容存在一起，才答得出「這是哪一天的」。 */
type Loaded = { date: string; day: Day | null; failed: boolean };
export type Bookings = {
  bookings: Booking[]; unreadable: number;
  loading: boolean; failed: boolean; // failed：沒有任何東西可以看
  old: boolean; // 手上有，但最近一次重抓失敗
  reload: () => void;
  replace: (id: number, by: Booking | null) => void; // 後端已經確認的結果：換成 by，或拿掉
};
const NONE: Booking[] = [];

export function useBookings(date: string): Bookings {
  const [loaded, setLoaded] = useState<Loaded>({ date: "", day: null, failed: false });
  const [turn, setTurn] = useState(0);
  const flying = useRef<AbortController>(null);
  useEffect(() => {
    const mine = flying.current = new AbortController();
    getBookings(date, mine.signal).then(
      (day) => { if (!mine.signal.aborted) setLoaded({ date, day, failed: false }); },
      () => { if (!mine.signal.aborted) setLoaded((now) => ({ date, day: now.date === date ? now.day : null, failed: true })); },
    );
    return () => mine.abort();
  }, [date, turn]);
  const reload = useCallback(() => {
    flying.current?.abort(); // 不等 effect 清理：中間這一小段，舊的回應也不能進來
    setTurn((n) => n + 1);
  }, []);
  // 寫入成功時，後端的答覆就是最新的，先照它改，再重問一次整天。重問剛好失敗，畫面也不會退回舊的。
  const replace = useCallback((id: number, by: Booking | null) => {
    reload();
    setLoaded((now) => (now.day ? { ...now, day: { ...now.day, rows: [...now.day.rows.filter((x) => x.id !== id), ...(by?.date === now.date ? [by] : [])] } } : now));
  }, [reload]);
  const here = loaded.date === date, day = here ? loaded.day : null, failed = here && loaded.failed;
  return { bookings: day?.rows ?? NONE, unreadable: day?.unreadable ?? 0, loading: !here || (!day && !failed), failed: failed && !day, old: failed && !!day, reload, replace };
}
