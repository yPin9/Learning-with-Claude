import type { Booking, Room } from "../../shared/domain.ts";
import { createRoot } from "../mini/react.ts";
import { Board } from "./Board.tsx";
import { showIdentity } from "./identity.tsx";
import { showList } from "./list.tsx";
import { showNotes } from "./notes.tsx";
import "./style.css";

const container = document.getElementById("root")!; // index.html 裡一定有
const how = new URLSearchParams(location.search).get("key");
switch (location.pathname) {
  case "/list": showList(container, how); break;
  case "/notes": showNotes(container, how); break;
  case "/identity": showIdentity(container); break;
  default: await showBoard();
}

async function showBoard(): Promise<void> {
  // 回應直接當成這個型別：這裡的後端是自己的，正式程式要檢查（Ch 10）。
  const get = async <T,>(path: string) => (await (await fetch(path)).json()) as T;
  const [rooms, bookings] = await Promise.all([get<Room[]>("/api/rooms"), get<Booking[]>("/api/bookings?date=2026-12-02")]);
  const root = createRoot(container);
  let query = "";

  function draw(): void {
    root.render(
      <>
        <header>
          <h1>排程板</h1>
          <label>找會議室 <input id="query" value={query} onInput={(e) => { query = e.currentTarget.value; draw(); }} /></label>
        </header>
        <main><Board rooms={rooms.filter((r) => r.name.toLowerCase().includes(query.toLowerCase()))} bookings={bookings} /></main>
      </>,
    );
  }
  draw();
}
