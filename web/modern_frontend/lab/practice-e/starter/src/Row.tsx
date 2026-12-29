import { memo } from "react";
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking, type Room } from "../../shared/domain.ts";
import { useData, useShownDay } from "./BoardContext.tsx";
import { Slot } from "./Slot.tsx";

export const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => toTime(OPEN + i * SLOT));

export const Row = memo(function Row({ room, onEdit }: { room: Room; onEdit: (b: Booking) => void }) {
  const day = useShownDay();
  return (
    <div className="row" data-room={room.id}>
      <span className="room">{room.name}<small>{room.capacity} 人</small></span>
      {day.status === "ready" ? (
        <>
          {SLOTS.map((t) => <Slot key={t} room={room.id} start={t} />)}
          {day.rows.filter((b) => b.room === room.id).map((b) => <Block key={b.id} booking={b} onEdit={onEdit} />)}
        </>
      ) : <span className={`waiting ${day.status}`} /> /* 不知道就不畫空格，免得有人按下去 */}
    </div>
  );
});

/** 自己的預約可以點開來改；別人的只能看（R4）。 */
function Block({ booking, onEdit }: { booking: Booking; onEdit: (b: Booking) => void }) {
  const { me } = useData();
  const column = (t: string) => (toMinutes(t) - OPEN) / SLOT + 2;
  const place = { "data-id": booking.id, style: { gridColumn: `${column(booking.start)} / ${column(booking.end)}` } };
  const text = <>{booking.title}{booking.bookedFor && <small>（{booking.bookedFor}）</small>}</>;
  if (booking.owner !== me) return <div className="block" {...place}>{text}</div>;
  return <button type="button" className="block mine" aria-haspopup="dialog" onClick={() => onEdit(booking)} {...place}>{text}</button>;
}
