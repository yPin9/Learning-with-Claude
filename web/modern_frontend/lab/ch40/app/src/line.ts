// 「現在看到的是什麼時候的資料」與「有沒有新版」。這兩件事由 React 外面的東西決定，所以放外部 store（Ch 18）。
import { useSyncExternalStore } from "react";

/** live：剛從後端拿到。waiting：先看存的，新的還在路上。saved：連不上，只有存的。missing：連不上，也沒有存過。 */
export type Source = { is: "live" } | { is: "waiting" | "saved"; at: number } | { is: "missing" };
type Line = { source: Source; cancels: number[]; update: (() => void) | null };

let line: Line = { source: { is: "live" }, cancels: [], update: null };
const listeners = new Set<() => void>();
export function setLine(change: Partial<Line>): void {
  line = { ...line, ...change };
  for (const fn of listeners) fn();
}
const subscribe = (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn); }; };
export const useLine = () => useSyncExternalStore(subscribe, () => line);
