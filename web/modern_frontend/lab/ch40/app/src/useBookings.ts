// 從 ch25/app 的版本接：讀到就存一份；讀不到，或等超過一秒，就拿存的那份出來，並說清楚是幾點的。
import { useCallback, useEffect, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { getBookings } from "./api.ts";
import { flush } from "./cancels.ts";
import { setLine } from "./line.ts";
import { recall, remember } from "./saved.ts";

const PATIENCE = 10_000, LATE = 1_000; // 十秒算失敗；一秒還沒回來就先給舊的
type Loaded = { date: string; rows: Booking[]; failed: boolean };

export function useBookings(date: string): { bookings: Booking[]; loading: boolean; failed: boolean; reload: () => void } {
  const [loaded, setLoaded] = useState<Loaded>({ date: "", rows: [], failed: false });
  const [turn, setTurn] = useState(0);
  const reload = useCallback(() => setTurn((n) => n + 1), []);
  useEffect(() => {
    const mine = new AbortController();
    let answered = false;
    async function fallBack(failed: boolean) {
      const saved = await recall(date).catch(() => undefined); // 儲存空間壞掉，就當作沒存過
      if (mine.signal.aborted || (answered && !failed)) return; // 找舊資料的時候，新的已經到了
      if (saved) setLoaded({ date, rows: saved.rows, failed });
      else if (failed) setLoaded((old) => ({ date, rows: old.date === date ? old.rows : [], failed }));
      if (saved) setLine({ source: { is: failed ? "saved" : "waiting", at: saved.at } });
      else if (failed) setLine({ source: { is: "missing" } });
    }
    const late = setTimeout(() => fallBack(false), LATE);
    getBookings(date, AbortSignal.any([mine.signal, AbortSignal.timeout(PATIENCE)])).then(
      async (rows) => {
        if (mine.signal.aborted) return;
        answered = true;
        setLoaded({ date, rows, failed: false });
        setLine({ source: { is: "live" } });
        await remember(date, rows).catch((e: unknown) => console.warn("沒有存成", e)); // 存不了也不影響這次看
        if (await flush()) reload(); // 剛拿到回應，表示真的連得上，比 navigator.onLine 可靠
      },
      () => { if (!mine.signal.aborted) void fallBack(true); },
    ).finally(() => clearTimeout(late));
    return () => { mine.abort(); clearTimeout(late); };
  }, [date, turn, reload]);
  useEffect(() => { // online 事件只當成「可以再試一次」的提示
    window.addEventListener("online", reload);
    return () => window.removeEventListener("online", reload);
  }, [reload]);
  return { bookings: loaded.rows, loading: loaded.date !== date, failed: loaded.date === date && loaded.failed, reload };
}
