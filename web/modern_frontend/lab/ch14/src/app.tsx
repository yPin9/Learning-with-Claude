// 有狀態的排程板：日期、搜尋、抓資料都在元件裡，不再需要模組變數與 draw()。
import { addDays, type Booking, type Room } from "../../shared/domain.ts";
import { useEffect, useState } from "../mini/react.ts";
import { Board } from "./Board.tsx";

function useJson<T>(path: string, empty: T): T {
  const [data, setData] = useState(empty);
  useEffect(() => {
    let ignore = false; // 換了路徑之後，舊的回應到了也不要用
    fetch(path).then((r) => r.json()).then((body: T) => { if (!ignore) setData(body); });
    return () => { ignore = true; };
  }, [path]);
  return data;
}

export function App() {
  const [date, setDate] = useState("2026-12-02");
  const [query, setQuery] = useState("");
  const rooms = useJson<Room[]>("/api/rooms", []);
  const bookings = useJson<Booking[]>(`/api/bookings?date=${date}`, []);
  return (
    <>
      <header>
        <h1>排程板</h1>
        <button type="button" onClick={() => setDate((d) => addDays(d, -1))}>前一天</button>
        <strong id="date">{date}</strong>
        <button type="button" onClick={() => setDate((d) => addDays(d, 1))}>後一天</button>
        <label>找會議室 <input id="query" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      </header>
      <main><Board rooms={rooms.filter((r) => r.name.toLowerCase().includes(query.toLowerCase()))} bookings={bookings} /></main>
    </>
  );
}
