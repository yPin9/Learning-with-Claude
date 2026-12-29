import { useCallback, useEffect, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { getBookings } from "./api.ts";

export function useBookings(date: string): { bookings: Booking[]; loading: boolean; reload: () => void } {
  // 資料和「它是哪一天的」存在一起，畫面才不會把舊資料配上新標題。
  const [loaded, setLoaded] = useState<{ date: string; rows: Booking[] }>({ date: "", rows: [] });
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getBookings(date, controller.signal).then(
      (rows) => { if (!controller.signal.aborted) setLoaded({ date, rows }); },
      (e: unknown) => { if (!controller.signal.aborted) console.warn("讀取預約失敗", e); },
    );
    return () => controller.abort();
  }, [date, turn]);
  const reload = useCallback(() => setTurn((n) => n + 1), []);
  const loading = loaded.date !== date;
  return { bookings: loading ? NONE : loaded.rows, loading, reload };
}
const NONE: Booking[] = [];
