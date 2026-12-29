import { useBoard } from "./BoardContext.tsx";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { visibleRooms } from "./visibleRooms.ts";

export function Board() {
  const { rooms, query, bookings } = useBoard();
  const visible = visibleRooms(rooms, query);
  probe("Board");
  return (
    <section id="board">
      <div className="row hours">
        <span className="room" />
        {SLOTS.map((t) => <span key={t}>{t.endsWith("00") ? t.slice(0, 2) : ""}</span>)}
      </div>
      {visible.map((room) => (
        <Row key={room.id} room={room} bookings={bookings.filter((b) => b.room === room.id)} />
      ))}
    </section>
  );
}
