import { memo } from "react";
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking, type Room } from "../../shared/domain.ts";
import { useData } from "./BoardContext.tsx";
import { Slot } from "./Slot.tsx";

export const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => toTime(OPEN + i * SLOT));

// memo 有效的前提：room 是同一個物件、picked 是字串或 null。預約在這裡自己拿，不從 Board 傳 filter 出來的新陣列。
export const Row = memo(function Row({ room, picked }: { room: Room; picked: string | null }) {
  const bookings = useData().bookings.filter((b) => b.room === room.id);
  return (
    <div className="row" data-room={room.id}>
      <span className="room">{room.name}<small>{room.capacity} 人</small></span>
      {SLOTS.map((t) => <Slot key={t} room={room.id} start={t} on={picked === t} />)}
      {bookings.map((b) => <Block key={b.id} booking={b} />)}
    </div>
  );
});

function Block({ booking }: { booking: Booking }) {
  const { me } = useData();
  const from = (toMinutes(booking.start) - OPEN) / SLOT + 2;
  const to = (toMinutes(booking.end) - OPEN) / SLOT + 2;
  return (
    <div className={booking.owner === me ? "block mine" : "block"} data-id={booking.id} style={{ gridColumn: `${from} / ${to}` }}>
      {booking.title}
      {booking.bookedFor && <small>（{booking.bookedFor}）</small>}
    </div>
  );
}
