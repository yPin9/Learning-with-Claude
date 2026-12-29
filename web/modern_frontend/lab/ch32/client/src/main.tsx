// 對照組：同樣的畫面，全部在瀏覽器執行，資料走 API。
import { useEffect, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { addDays, type Booking, type Room } from "../../shared/domain.ts";
import { getBookings, getRooms } from "./api.ts";
import { formatDate } from "./format.ts";
import { buildReport } from "./report.ts";

function Page() {
  const [date, setDate] = useState("2026-12-02");
  const [data, setData] = useState<{ rooms: Room[]; bookings: Booking[] } | null>(null);
  const [query, setQuery] = useState("");
  useEffect(() => {
    const stop = new AbortController();
    void Promise.all([getRooms(stop.signal), getBookings(date, stop.signal)]).then(([rooms, bookings]) => setData({ rooms, bookings }), () => {});
    return () => stop.abort();
  }, [date]);
  if (!data) return <p>讀取中…</p>;
  const { rooms, bookings } = data;
  return (
    <>
      <h1 id="date">{formatDate(date)}</h1>
      <button id="next" type="button" onClick={() => setDate(addDays(date, 1))}>後一天</button>
      <label>找會議室 <input id="query" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <ul id="rooms">
        {rooms.filter((r) => r.name.toLowerCase().includes(query.trim().toLowerCase())).map((r) => (
          <li key={r.id}>{r.name}（{r.capacity} 人）：{bookings.filter((b) => b.room === r.id).map((b) => `${b.start}–${b.end} ${b.title}`).join("、") || "整天空著"}</li>
        ))}
      </ul>
      <Fold title="使用率報表"><pre id="report">{buildReport(rooms, bookings)}</pre></Fold>
    </>
  );
}

function Fold({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return <section><button id="fold" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{title}</button>{open && children}</section>;
}

createRoot(document.getElementById("root")!).render(<Page />);
