// 每個元件各有一個常見寫法。編譯器會優化哪幾個、跳過哪幾個？用 node ch39/report.ts ch39/rules.tsx 看。
import { useEffect, useRef, useState } from "react";
import type { Booking } from "../shared/domain.ts";

export function Fine({ bookings }: { bookings: Booking[] }) {
  const mine = bookings.filter((b) => b.owner === "yijun");
  return <p>{mine.length}</p>;
}
export function SortsProps({ bookings }: { bookings: Booking[] }) {
  bookings.sort((a, b) => a.start.localeCompare(b.start)); // 就地排序，改到別人的陣列
  return <p>{bookings[0]?.title}</p>;
}
export function ReadsRef({ value }: { value: number }) {
  const last = useRef(value);
  const up = value > last.current; // 在渲染裡讀 ref
  useEffect(() => { last.current = value; });
  return <p>{up ? "上升" : "持平"}</p>;
}
export function HookInIf({ open }: { open: boolean }) {
  if (open) useEffect(() => { document.title = "開著"; });
  return <p>{String(open)}</p>;
}
export function Silenced({ date, load }: { date: string; load: (d: string) => void }) {
  useEffect(() => {
    load(date);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [date]);
  return <p>{date}</p>;
}
export function Finally({ text }: { text: string }) {
  let n = 0;
  try { n = JSON.parse(text).length; } finally { n += 1; }
  return <p>{n}</p>;
}
export function OptedOut({ bookings }: { bookings: Booking[] }) {
  "use no memo";
  return <p>{bookings.map((b) => b.title).join("、")}</p>;
}
export function useToday(bookings: Booking[]) {
  return bookings.filter((b) => b.date === "2026-12-02"); // 名字像 hook，卻沒有呼叫任何 hook
}
export function Clock() {
  const [n, setN] = useState(0);
  return <button type="button" onClick={() => setN(n + 1)}>{new Date().toISOString()} {n}</button>; // 每次渲染結果都不同
}
