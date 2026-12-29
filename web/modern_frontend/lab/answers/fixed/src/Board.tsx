import { useData, useSearch } from "./BoardContext.tsx";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { useVisibleRooms } from "./useVisibleRooms.ts";

export function Board() {
  const { rooms, loading } = useData();
  const { query } = useSearch();
  const visible = useVisibleRooms(rooms, query);
  probe("Board");
  return (
    <section id="board" aria-busy={loading}>
      {loading && <output>讀取中…</output>}
      <div className="row hours">
        <span className="room" />
        {SLOTS.map((t) => <span key={t}>{t.endsWith("00") ? t.slice(0, 2) : ""}</span>)}
      </div>
      {visible.map((room) => <Row key={room.id} room={room} />)}
    </section>
  );
}
