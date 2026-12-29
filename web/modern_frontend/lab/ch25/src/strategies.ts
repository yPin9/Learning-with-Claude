// 同一件事的幾種寫法：日期變了就去抓那一天。差別只在「回應到了，要不要用」。
import { useEffect, useRef, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { load } from "./load.ts";

export type Shown = { rows: Booking[]; loading: boolean; error: string };
const NOTHING: Shown = { rows: [], loading: true, error: "" };
const text = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** v1 的寫法：誰到了就用誰。 */
export function useNaive(date: string): Shown {
  const [shown, setShown] = useState(NOTHING);
  useEffect(() => {
    load(date).then((rows) => setShown({ rows, loading: false, error: "" }), (e) => setShown({ rows: [], loading: false, error: text(e) }));
  }, [date]);
  return shown;
}

/** 忽略過期：每一輪 effect 有自己的旗標，清理時立起來。請求照樣跑完，只是不採用。 */
export function useIgnore(date: string): Shown {
  const [shown, setShown] = useState(NOTHING);
  useEffect(() => {
    let stale = false;
    load(date).then(
      (rows) => { if (!stale) setShown({ rows, loading: false, error: "" }); },
      (e) => { if (!stale) setShown({ rows: [], loading: false, error: text(e) }); },
    );
    return () => { stale = true; };
  }, [date]);
  return shown;
}

/** 取消：旗標換成 signal，多做一件事，叫瀏覽器不要再等。 */
export function useAbort(date: string): Shown {
  const [shown, setShown] = useState(NOTHING);
  useEffect(() => {
    const controller = new AbortController(), { signal } = controller;
    load(date, signal).then(
      (rows) => { if (!signal.aborted) setShown({ rows, loading: false, error: "" }); },
      (e) => { if (!signal.aborted) setShown({ rows: [], loading: false, error: text(e) }); },
    );
    return () => controller.abort();
  }, [date]);
  return shown;
}

/** 序號：送出時領號，回來時只認最後一號。不靠 effect 的清理，寫在事件處理函式裡也能用。 */
export function useLatest(date: string): Shown {
  const [shown, setShown] = useState(NOTHING);
  const last = useRef(0);
  useEffect(() => {
    const mine = ++last.current;
    load(date).then(
      (rows) => { if (mine === last.current) setShown({ rows, loading: false, error: "" }); },
      (e) => { if (mine === last.current) setShown({ rows: [], loading: false, error: text(e) }); },
    );
  }, [date]);
  return shown;
}

/** 只往前走：比畫面上的新就用。中間結果會露臉，適合「一邊打字一邊看建議」。 */
export function useForward(date: string): Shown {
  const [shown, setShown] = useState(NOTHING);
  const last = useRef(0), applied = useRef(0);
  useEffect(() => {
    const mine = ++last.current;
    load(date).then((rows) => {
      if (mine < applied.current) return;
      applied.current = mine;
      setShown({ rows, loading: false, error: "" });
    }, () => {});
  }, [date]);
  return shown;
}

/** 防抖：停手 200 毫秒才送。沒有處理「已經送出去的那幾個」。 */
export function useDebounce(date: string): Shown {
  const [shown, setShown] = useState(NOTHING);
  useEffect(() => {
    const id = setTimeout(() => load(date).then((rows) => setShown({ rows, loading: false, error: "" }), () => {}), 200);
    return () => clearTimeout(id);
  }, [date]);
  return shown;
}

/** 看起來沒問題的取消版：讀取中另外存，用 finally 關掉。 */
export function useFinally(date: string): Shown {
  const [rows, setRows] = useState<Booking[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    load(date, controller.signal).then(setRows).catch(() => {}).finally(() => setLoading(false));
    return () => controller.abort();
  }, [date]);
  return { rows, loading, error: "" };
}
