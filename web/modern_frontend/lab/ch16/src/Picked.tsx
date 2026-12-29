// 同一個選取，一份存整個物件、一份只存 id。資料更新之後，兩邊各顯示什麼。
import { useEffect, useState } from "react";
import type { Booking } from "../../shared/domain.ts";

const load = async () => (await (await fetch("/api/bookings?date=2026-12-02")).json()) as Booking[]; // 示範用，正式程式要檢查（Ch 10）

export function Picked() {
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [copy, setCopy] = useState<Booking | null>(null);
  const [pickedId, setPickedId] = useState<number | null>(null);
  useEffect(() => { void load().then(setBookings); }, []);
  const picked = bookings.find((b) => b.id === pickedId); // 每次渲染從清單裡找
  const show = (b: Booking | null | undefined) => (b ? `${b.title} ${b.start}–${b.end}` : "沒有選取");
  return (
    <>
      {bookings.map((b) => (
        <button key={b.id} type="button" onClick={() => { setCopy(b); setPickedId(b.id); }}>{show(b)}</button>
      ))}
      <button type="button" id="reload" onClick={() => void load().then(setBookings)}>重新抓</button>
      <p id="copy">{show(copy)}</p>
      <p id="id">{show(picked)}</p>
    </>
  );
}
