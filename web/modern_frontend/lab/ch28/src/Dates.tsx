// 換日期的空窗，五種寫法。資料用模組層級的 Map 快取，同一天永遠是同一個 Promise。
import { Suspense, use, useDeferredValue, useEffect, useLayoutEffect, useState, useTransition } from "react";
import { addDays, type Booking } from "../../shared/domain.ts";
import { note } from "./log.ts";

const how = new URLSearchParams(location.search).get("how") ?? "suspense";
const days = new Map<string, Promise<Booking[]>>();
function day(date: string): Promise<Booking[]> {
  let p = days.get(date);
  if (!p) days.set(date, (p = fetch(`/api/bookings?date=${date}`).then((r) => r.json() as Promise<Booking[]>))); // 實驗頁，後端是自己的
  return p;
}
const Wait = () => { useLayoutEffect(() => note("讀取中")); return <p id="grid" aria-busy="true">讀取中</p>; };
function Grid({ rows, date, busy = false }: { rows: Booking[]; date: string; busy?: boolean }) {
  useLayoutEffect(() => note(date.slice(5)));
  return <p id="grid" aria-busy={busy}>{rows.map((b) => b.title).join("、")}</p>;
}
const Read = ({ date, busy }: { date: string; busy?: boolean }) => <Grid rows={use(day(date))} date={date} busy={busy ?? false} />;

/** 不用 Suspense：資料和日期一起存，對不上就是讀取中（Ch 25）。 */
function Flag({ date }: { date: string }) {
  const [got, setGot] = useState<{ date: string; rows: Booking[] }>();
  useEffect(() => { let stale = false; void day(date).then((rows) => { if (!stale) setGot({ date, rows }); }); return () => { stale = true; }; }, [date]);
  return got?.date === date ? <Grid rows={got.rows} date={date} /> : <Wait />;
}
export function Dates() {
  const [date, setDate] = useState("2026-12-02"), [pending, start] = useTransition(), later = useDeferredValue(date);
  const next = () => {
    if (how === "transition") start(() => setDate(addDays(date, 1)));
    else if (how === "updater") start(() => setDate((d) => addDays(d, 1)));
    else setDate(addDays(date, 1)); // Header.tsx 的寫法
  };
  return (
    <>
      <h1>{date}</h1>
      <button type="button" onClick={next}>後一天</button><button type="button" onClick={() => setDate(addDays(date, -1))}>前一天</button>
      {how === "flag" ? <Flag date={date} />
        : how === "deferred" ? <Suspense fallback={<Wait />}><Read date={later} busy={later !== date} /></Suspense>
        : how === "suspense" ? <Suspense key={date} fallback={<Wait />}><Read date={date} /></Suspense> // key：不同的一天是不同的內容
        : <Suspense fallback={<Wait />}><Read date={date} busy={pending} /></Suspense>}
    </>
  );
}
