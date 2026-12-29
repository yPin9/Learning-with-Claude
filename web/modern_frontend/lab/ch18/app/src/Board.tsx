import { useData, useSearch, useSelection } from "./BoardContext.tsx";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { useVisibleRooms } from "./useVisibleRooms.ts";

export function Board() {
  const { rooms } = useData();
  const { query } = useSearch();
  const selection = useSelection();
  const visible = useVisibleRooms(rooms, query);
  probe("Board");
  return (
    <section id="board">
      <div className="row hours">
        <span className="room" />
        {SLOTS.map((t) => <span key={t}>{t.endsWith("00") ? t.slice(0, 2) : ""}</span>)}
      </div>
      {/* 每一列只拿到「自己哪一格被選」。傳整個 selection 的話，每一列的 props 都會變。 */}
      {visible.map((room) => <Row key={room.id} room={room} picked={selection?.room === room.id ? selection.start : null} />)}
    </section>
  );
}
