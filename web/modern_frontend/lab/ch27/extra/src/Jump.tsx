// 日期放在哪裡，決定 startTransition 有沒有用。
import { startTransition, Suspense, use, useState, useSyncExternalStore } from "react";
import type { Booking } from "../../shared/domain.ts";

const cache = new Map<string, Promise<Booking[]>>(); // Promise 不能在渲染裡重建，見 Ch 28
const day = (date: string) => {
  const url = `/api/bookings?date=${date}`;
  if (!cache.has(url)) cache.set(url, fetch(url).then((r) => r.json()));
  return cache.get(url)!; // 上一行剛放進去
};
const read = () => new URLSearchParams(location.search).get("date") ?? "2026-12-02";
const listeners = new Set<() => void>();
const subscribe = (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn); }; };
const push = (d: string) => history.pushState(null, "", `?date=${d}`);

export function FromStore() {
  const date = useSyncExternalStore(subscribe, read);
  return <Shell date={date} go={(d) => { push(d); for (const fn of listeners) fn(); }} />;
}
export function FromState() {
  const [date, setDate] = useState(read);
  return <Shell date={date} go={(d) => { push(d); setDate(d); }} />;
}
function Shell({ date, go }: { date: string; go: (d: string) => void }) {
  return (
    <>
      <button type="button" onClick={() => startTransition(() => go("2026-12-03"))}>後一天</button>
      <Suspense fallback={<p id="wait">讀取中…</p>}><Titles date={date} /></Suspense>
    </>
  );
}
const Titles = ({ date }: { date: string }) => <p id="titles">{use(day(date)).map((b) => b.title).join("、")}</p>;
