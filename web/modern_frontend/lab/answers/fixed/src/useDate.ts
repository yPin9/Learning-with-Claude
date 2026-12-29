import { useCallback, useSyncExternalStore } from "react";

const TODAY = "2026-12-02";
const read = () => {
  const d = new URLSearchParams(location.search).get("date") ?? "";
  return /^\d{4}-\d{2}-\d{2}$/.test(d) && !Number.isNaN(Date.parse(d)) ? d : TODAY;
};
const listeners = new Set<() => void>();
const subscribe = (fn: () => void) => {
  listeners.add(fn);
  addEventListener("popstate", fn);
  return () => { listeners.delete(fn); removeEventListener("popstate", fn); };
};

export function useDate(): [string, (d: string) => void] {
  const date = useSyncExternalStore(subscribe, read);
  const setDate = useCallback((d: string) => {
    history.pushState(null, "", `?date=${d}`);
    for (const fn of listeners) fn();
  }, []);
  return [date, setDate];
}
