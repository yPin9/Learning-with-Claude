import { useCallback, useEffect, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { getBookings } from "./api.ts";

const PATIENCE = 10_000; // 超過這個時間就算失敗，不讓畫面永遠停在讀取中
/** rows 和「它是哪一天的」一起存，才答得出畫面上的資料對不對得上標題。 */
type Loaded = { date: string; rows: Booking[]; failed: boolean };

export function useBookings(date: string): { bookings: Booking[]; loading: boolean; failed: boolean; reload: () => void } {
  const [loaded, setLoaded] = useState<Loaded>({ date: "", rows: [], failed: false });
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    const mine = new AbortController(); // 每一輪自己一個，用過就作廢
    getBookings(date, AbortSignal.any([mine.signal, AbortSignal.timeout(PATIENCE)])).then(
      (rows) => { if (!mine.signal.aborted) setLoaded({ date, rows, failed: false }); },
      (e: unknown) => {
        if (mine.signal.aborted) return; // 是我們不要了，不算失敗。看 signal，不看錯誤的名稱
        console.warn(`讀取 ${date} 的預約失敗`, e);
        setLoaded((old) => ({ date, rows: old.date === date ? old.rows : [], failed: true })); // 同一天的舊資料可以留，別天的不行
      },
    );
    return () => mine.abort();
  }, [date, turn]);
  const reload = useCallback(() => setTurn((n) => n + 1), []); // 永遠同一個函式，抓的永遠是目前的日期
  return { bookings: loaded.rows, loading: loaded.date !== date, failed: loaded.date === date && loaded.failed, reload };
}
