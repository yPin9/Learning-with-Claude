import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking, type Room } from "../../shared/domain.ts";

const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => toTime(OPEN + i * SLOT));

export function Board({ rooms, bookings }: { rooms: Room[]; bookings: Booking[] }) {
  return (
    <section id="board">
      <div className="row hours">
        <span className="room" />
        {SLOTS.map((t) => <span key={t}>{t.endsWith("00") ? t.slice(0, 2) : ""}</span>)}
      </div>
      {rooms.map((room) => <Row key={room.id} room={room} bookings={bookings.filter((b) => b.room === room.id)} />)}
    </section>
  );
}

function Row({ room, bookings }: { room: Room; bookings: Booking[] }) {
  return (
    <div className="row" data-room={room.id}>
      <span className="room">{room.name}<small>{room.capacity} 人</small></span>
      {SLOTS.map((t) => <div key={t} className="slot" data-start={t} />)}
      {bookings.map((b) => <Block key={b.id} booking={b} />)}
    </div>
  );
}

function Block({ booking }: { booking: Booking }) {
  const column = (time: string) => (toMinutes(time) - OPEN) / SLOT + 2;
  return (
    <div className={booking.owner === "yijun" ? "block mine" : "block"} data-id={booking.id} style={{ gridColumn: `${column(booking.start)} / ${column(booking.end)}` }}>
      {booking.title}
      {booking.bookedFor && <small>（{booking.bookedFor}）</small>}
    </div>
  );
}
