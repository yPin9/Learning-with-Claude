// 對照組二：和 ch32/client 相同，但報表按了才下載。只示範大小，載入失敗的處理見 Ch 35。
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { addDays, type Booking, type Room } from "../../shared/domain.ts";
import { getBookings, getRooms } from "./api.ts";
import { formatDate } from "./format.ts";

type Build = typeof import("./report.ts").buildReport;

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
      <Report rooms={rooms} bookings={bookings} />
    </>
  );
}

function Report({ rooms, bookings }: { rooms: Room[]; bookings: Booking[] }) {
  const [build, setBuild] = useState<Build | null>(null);
  const toggle = () => { if (build) setBuild(null); else void import("./report.ts").then((m) => setBuild(() => m.buildReport)); };
  return <section><button id="fold" type="button" aria-expanded={build !== null} onClick={toggle}>使用率報表</button>{build && <pre id="report">{build(rooms, bookings)}</pre>}</section>;
}

createRoot(document.getElementById("root")!).render(<Page />);
